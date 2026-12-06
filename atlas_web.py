"""Atlas online (Render). Usa o atlas_app2.py sem o alterar.

A memória e os ficheiros ficam num repositório PRIVADO do GitHub,
porque o disco grátis do Render apaga-se quando o serviço reinicia.
Se editares a memória diretamente no GitHub, reinicia o serviço.
"""
import os, json, base64, tempfile
import urllib.request, urllib.error
from urllib.parse import quote

import atlas_chat
atlas_chat.PASTA = os.path.dirname(os.path.abspath(__file__))  # onde está o AGENTS.md

import atlas_app2
from atlas_chat import achar, ler

DADOS = os.path.join(tempfile.gettempdir(), "atlas-memoria")
FICHEIROS = os.path.join(DADOS, "ficheiros")
F_MEMORIA = os.path.join(DADOS, "MEMORY.md")


def variavel(nome):
    valor = os.environ.get(nome, "").strip()
    if not valor:
        raise SystemExit("Falta a variável " + nome + " no Render.")
    return valor


class Cofre:
    """Copia a memória de e para o GitHub."""

    def __init__(self, repo, token):
        self.base = "https://api.github.com/repos/" + repo
        self.token = token
        self.enviado = {}  # caminho -> (conteúdo, sha) que já está no GitHub

    def pedir(self, url, dados=None, metodo="GET"):
        pedido = urllib.request.Request(
            url, method=metodo,
            data=json.dumps(dados).encode() if dados else None,
            headers={"Authorization": "Bearer " + self.token,
                     "Accept": "application/vnd.github+json",
                     "User-Agent": "atlas-ai"})
        with urllib.request.urlopen(pedido, timeout=30) as r:
            return json.load(r)

    def listar(self, caminho):
        try:
            return self.pedir(self.base + "/contents" + caminho)
        except urllib.error.HTTPError as e:
            if e.code == 404:  # pasta ainda não existe
                return []
            raise

    def descarregar(self):
        if not self.pedir(self.base).get("private"):
            raise SystemExit("O repositório da memória tem de ser PRIVADO.")
        os.makedirs(FICHEIROS, exist_ok=True)
        for item in self.listar("") + self.listar("/ficheiros"):
            caminho = item["path"]
            if item["type"] != "file" or not (
                    caminho == "MEMORY.md" or caminho.startswith("ficheiros/")):
                continue
            ficheiro = self.pedir(self.base + "/contents/" + quote(caminho))
            conteudo = base64.b64decode(ficheiro["content"])
            with open(os.path.join(DADOS, caminho), "wb") as f:
                f.write(conteudo)
            self.enviado[caminho] = (conteudo, ficheiro["sha"])

    def guardar(self):
        """Envia o que mudou. Devolve um aviso se falhar, ou None."""
        try:
            nomes = ["ficheiros/" + n for n in sorted(os.listdir(FICHEIROS))]
            for caminho in ["MEMORY.md"] + nomes:
                local = os.path.join(DADOS, caminho)
                if not os.path.isfile(local):
                    continue
                with open(local, "rb") as f:
                    conteudo = f.read()
                antigo, sha = self.enviado.get(caminho, (None, None))
                if conteudo == antigo:
                    continue
                dados = {"message": "Atlas: guardar " + caminho,
                         "content": base64.b64encode(conteudo).decode()}
                if sha:
                    dados["sha"] = sha
                r = self.pedir(self.base + "/contents/" + quote(caminho), dados, "PUT")
                self.enviado[caminho] = (conteudo, r["content"]["sha"])
        except Exception as e:
            print("Erro ao guardar no GitHub:", repr(e), flush=True)
            return "⚠️ Não consegui guardar no GitHub. Vê os Logs no Render."
        return None


def ligar_cofre(atlas, cofre):
    """Depois de cada ação, guarda no GitHub."""
    responder, botao = atlas["responder"], atlas["botao"]

    def responder_e_guardar(texto):
        resposta = responder(texto)
        aviso = cofre.guardar()
        return resposta + ("\n\n" + aviso if aviso else "")

    def botao_e_guardar(autorizado):
        for passo in botao(autorizado):
            cofre.guardar()
            yield passo
        aviso = cofre.guardar()
        if aviso:
            atlas["conversa"].append({"role": "assistant", "content": aviso})

    atlas["responder"], atlas["botao"] = responder_e_guardar, botao_e_guardar


class _Modelos:
    """Regista o erro verdadeiro do Gemini e, se o servidor dele falhar,
    tenta o modelo de reserva."""

    def __init__(self, modelos, errors, reserva):
        self.modelos, self.errors, self.reserva = modelos, errors, reserva

    def generate_content(self, model, contents, config=None):
        try:
            return self.modelos.generate_content(model=model, contents=contents, config=config)
        except Exception as e:
            print("Erro do Gemini com " + str(model) + ":", repr(e)[:600], flush=True)
            if isinstance(e, self.errors.ServerError) and model != self.reserva:
                return self.generate_content(self.reserva, contents, config)
            raise


class _Cliente:
    def __init__(self, client, errors, reserva):
        self.models = _Modelos(client.models, errors, reserva)


def main():
    import gradio as gr
    from google import genai
    from google.genai import types, errors

    variavel("GEMINI_API_KEY")
    senha = variavel("ATLAS_SENHA")
    if len(senha) < 10:
        raise SystemExit("A ATLAS_SENHA tem de ter pelo menos 10 caracteres.")
    cofre = Cofre(variavel("MEMORIA_REPO"), variavel("GITHUB_TOKEN"))
    cofre.descarregar()

    if not os.path.exists(F_MEMORIA):  # primeira vez
        with open(F_MEMORIA, "w", encoding="utf-8") as f:
            f.write(ler(achar("MEM")))

    client = _Cliente(genai.Client(), errors, atlas_app2.MODELO_RESERVA)
    atlas = atlas_app2.criar_atlas(client, types, errors, F_MEMORIA, FICHEIROS)
    ligar_cofre(atlas, cofre)
    app = atlas_app2.construir(gr, atlas)
    app.queue().launch(server_name="0.0.0.0",
                       server_port=int(os.environ.get("PORT", "10000")),
                       auth=("atlas", senha))


if __name__ == "__main__":
    main()
