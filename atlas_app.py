"""Ecrã de chat do ATLAS (Gradio). Usa o atlas_chat.py sem o alterar."""
import os, re, time, shutil, html
from datetime import datetime, timezone, timedelta

from atlas_chat import PASTA, DRIVE, FICHEIROS, MODELO, achar, ler, nome_seguro


def tem_chave(texto):
    chave = os.environ.get("GEMINI_API_KEY", "")
    if chave and chave in texto:
        return True
    return bool(re.search(r"AIza[\w\-]{20,}|AQ\.[\w\-]{20,}", texto))


def criar_atlas(client, types, errors, f_memoria, pasta):
    historico = []   # o que o Gemini recebe
    conversa = []    # o que aparece no ecrã
    pendentes = []   # ficheiros à espera de Sim/Não
    avisos = []      # notas guardadas nesta resposta
    site = {"nome": None}

    def juntar_memoria(nota):
        with open(f_memoria, "a", encoding="utf-8") as f:
            f.write("\n- " + nota)

    # ---------- FERRAMENTAS ----------
    def guardar_nota(nota: str) -> str:
        """Guarda uma nota duradoura na memória do Atlas.

        Usa quando o utilizador disser algo sobre si que valha a pena lembrar
        em conversas futuras: nome, preferências, projetos, objetivos.
        Nunca guardes senhas, chaves de API nem dados pessoais delicados.

        Args:
            nota: A nota numa frase curta e clara.
        """
        nota = nota.strip()
        if not nota:
            return "Nota vazia, não guardei."
        if tem_chave(nota):
            return "Isto parece uma chave de API. Não guardei."
        if nota.lower() in ler(f_memoria).lower():
            return "Esta nota já existe na memória."
        juntar_memoria(nota)
        avisos.append("📝 Guardei na memória: " + nota)
        return "Nota guardada."

    def data_hora() -> str:
        """Devolve a data e a hora atuais em Angola (Luanda)."""
        agora = datetime.now(timezone(timedelta(hours=1)))
        return agora.strftime("%d/%m/%Y %H:%M")

    def guardar_ficheiro(nome: str, conteudo: str) -> str:
        """Pede para criar um ficheiro (.txt, .md ou um site .html) no Drive.

        O ficheiro só é criado depois de o utilizador tocar em Sim no ecrã.
        Nunca substitui um ficheiro que já existe.

        Args:
            nome: Nome do ficheiro, por exemplo plano-site.md ou loja.html
            conteudo: O texto completo do ficheiro.
        """
        if tem_chave(conteudo):
            return "O texto parece conter uma chave de API. Não guardei."
        if len(conteudo) > 50000:
            return "Ficheiro demasiado grande. Não guardei."
        pendentes.append((nome_seguro(nome), conteudo))
        return ("Pedido de autorização enviado. O ficheiro AINDA NÃO foi guardado: "
                "o utilizador vai tocar em Sim ou Não no ecrã.")

    def listar_ficheiros() -> str:
        """Lista os ficheiros que o Atlas já criou na pasta do Drive."""
        nomes = sorted(os.listdir(pasta))
        return "\n".join(nomes) if nomes else "Ainda não há ficheiros."

    def ler_ficheiro(nome: str) -> str:
        """Lê um ficheiro que o Atlas criou antes (usa listar_ficheiros para ver os nomes).

        Args:
            nome: Nome exato do ficheiro.
        """
        caminho = os.path.join(pasta, os.path.basename(str(nome).strip()))
        if not os.path.isfile(caminho):
            return "Esse ficheiro não existe."
        return ler(caminho)[:8000]

    def mostrar_site(nome: str) -> str:
        """Mostra no ecrã um site .html que o Atlas já guardou.

        Args:
            nome: Nome exato do ficheiro .html (usa listar_ficheiros para ver os nomes).
        """
        caminho = os.path.join(pasta, os.path.basename(str(nome).strip()))
        if not os.path.isfile(caminho) or not caminho.lower().endswith(".html"):
            return "Esse site não existe (se espera autorização, aparece depois do Sim)."
        site["nome"] = os.path.basename(caminho)
        return "Site mostrado no ecrã."

    sistema = (
        "Tu és o ATLAS AI. Responde sempre em português.\n\n"
        "## INSTRUÇÕES\n" + ler(achar("AGENT")) + "\n\n"
        "## MEMÓRIA\n" + ler(f_memoria) + "\n\n"
        "## FERRAMENTAS\n"
        "Tens estas ferramentas: guardar_nota, data_hora, guardar_ficheiro, listar_ficheiros, ler_ficheiro e mostrar_site. "
        "Usa guardar_nota por iniciativa própria, sem pedir licença, quando o utilizador "
        "disser algo importante e duradouro sobre si (nome, preferências, projetos). "
        "Não guardes conversa banal nem o que já está na memória. "
        "Nunca guardes senhas ou chaves. Depois de guardar, confirma numa frase curta. "
        "Quando o utilizador pedir um plano, lista ou texto para guardar, usa guardar_ficheiro. "
        "Essa ferramenta só PEDE autorização: nunca digas que o ficheiro foi guardado, "
        "diz ao utilizador para tocar em Sim ou Não. "
        "Quando o utilizador pedir um site, escreve uma página completa num único ficheiro .html "
        "(CSS dentro de <style>, sem bibliotecas externas, boa no telemóvel, em português) e "
        "usa guardar_ficheiro; o site aparece sozinho depois do Sim. "
        "Usa mostrar_site para voltar a mostrar um site já guardado."
    )

    config = types.GenerateContentConfig(
        system_instruction=sistema,
        tools=[guardar_nota, data_hora, guardar_ficheiro, listar_ficheiros, ler_ficheiro, mostrar_site],
    )

    def mensagem_gemini(papel, texto):
        return types.Content(role=papel, parts=[types.Part(text=texto)])

    def perguntar(texto):
        historico.append(mensagem_gemini("user", texto))
        antes = len(pendentes)
        problema = "O Gemini está ocupado. Tenta outra vez daqui a pouco."
        for tentativa in range(4):
            del pendentes[antes:]  # evita pedidos repetidos ao tentar de novo
            try:
                resp = client.models.generate_content(
                    model=MODELO, contents=historico, config=config
                )
                resposta = resp.text or (
                    "Preciso da tua autorização." if len(pendentes) > antes else "(sem resposta)")
                historico.append(mensagem_gemini("model", resposta))
                return resposta
            except errors.ServerError:
                time.sleep(3 * (tentativa + 1))
            except errors.APIError as e:
                if getattr(e, "code", None) == 429:
                    problema = "Chegaste ao limite do Gemini. Espera um pouco e tenta outra vez."
                else:
                    problema = "Erro do Gemini: " + str(getattr(e, "code", "")) + " " + str(getattr(e, "message", ""))
                break
            except Exception as e:
                print("Erro:", repr(e))
                problema = "Aconteceu um erro (" + type(e).__name__ + "). Vê o Colab."
                break
        del pendentes[antes:]
        historico.pop()
        return problema

    def registar(pedido, resposta):
        historico.append(mensagem_gemini("user", pedido))
        historico.append(mensagem_gemini("model", resposta))

    def responder(texto):
        if texto.lower() in ("memoria", "memória"):
            return ler(f_memoria) or "(memória vazia)"
        if texto.lower().startswith("lembrar:"):
            nota = texto[8:].strip()
            if not nota or tem_chave(nota):
                return "Não guardei: a nota está vazia ou parece uma chave."
            juntar_memoria(nota)
            registar("Guarda na memória: " + nota, "Guardado.")
            return "Guardei na memória."
        return perguntar(texto)

    def decidir(autorizado):
        if not pendentes:
            return
        nome, conteudo = pendentes.pop(0)
        if autorizado:
            base, ext = os.path.splitext(nome)
            caminho = os.path.join(pasta, nome)
            n = 2
            while os.path.exists(caminho):
                caminho = os.path.join(pasta, base + "_" + str(n) + ext)
                n += 1
            with open(caminho, "w", encoding="utf-8") as f:
                f.write(conteudo)
            final = os.path.basename(caminho)
            if final.lower().endswith(".html"):
                site["nome"] = final
            resposta = "✅ Guardei " + final + " no Drive (atlas-memoria/ficheiros)."
            registar("Autorizo criar " + nome + ".", resposta)
        else:
            resposta = "Está bem, não guardei " + nome + "."
            registar("Não autorizo criar " + nome + ".", resposta)
        conversa.append({"role": "assistant", "content": resposta})

    def pagina_do_site():
        if not site["nome"]:
            return ""
        pagina = html.escape(ler(os.path.join(pasta, site["nome"])), quote=True)
        return ('<iframe sandbox="allow-scripts" srcdoc="' + pagina + '" width="100%" height="520" '
                'style="border:1px solid #888;background:#fff"></iframe>')

    return {"conversa": conversa, "pendentes": pendentes, "avisos": avisos,
            "responder": responder, "decidir": decidir, "pagina_do_site": pagina_do_site}


def construir(gr, atlas):
    conversa, pendentes, avisos = atlas["conversa"], atlas["pendentes"], atlas["avisos"]

    def estado(limpar=False):
        pergunta = ""
        if pendentes:
            nome, conteudo = pendentes[0]
            pergunta = "**Autorizas criar `" + nome + "`?** (" + str(len(conteudo)) + " caracteres)"
        return (gr.update(value="") if limpar else gr.update(), list(conversa), pergunta,
                gr.update(visible=bool(pendentes)), atlas["pagina_do_site"]())

    def enviar(texto):
        texto = (texto or "").strip()
        if not texto:
            yield estado()
            return
        conversa.append({"role": "user", "content": texto})
        yield estado(limpar=True)  # mostra logo a tua mensagem
        avisos.clear()
        resposta = atlas["responder"](texto)
        if avisos:
            resposta += "\n\n" + "\n".join(avisos)
        conversa.append({"role": "assistant", "content": resposta})
        yield estado()

    def sim():
        atlas["decidir"](True)
        return estado()

    def nao():
        atlas["decidir"](False)
        return estado()

    with gr.Blocks(title="Atlas") as app:
        gr.Markdown("## 🤖 Atlas")
        try:
            chat = gr.Chatbot(type="messages", height=420, show_label=False)
        except TypeError:  # Gradio mais recente já não usa "type"
            chat = gr.Chatbot(height=420, show_label=False)
        with gr.Column(visible=False) as caixa_autorizar:
            pergunta = gr.Markdown()
            with gr.Row():
                botao_sim = gr.Button("✅ Sim", variant="primary")
                botao_nao = gr.Button("❌ Não")
        caixa = gr.Textbox(show_label=False, placeholder="Escreve ao Atlas")
        botao = gr.Button("Enviar")
        ecra_site = gr.HTML()

        saidas = [caixa, chat, pergunta, caixa_autorizar, ecra_site]
        fila = {"outputs": saidas, "concurrency_id": "atlas", "concurrency_limit": 1}
        caixa.submit(enviar, inputs=caixa, **fila)
        botao.click(enviar, inputs=caixa, **fila)
        botao_sim.click(sim, **fila)
        botao_nao.click(nao, **fila)
        app.load(estado, **fila)  # recupera a conversa se a página recarregar
    return app


def iniciar_app():
    from getpass import getpass
    import gradio as gr
    from google.colab import drive
    from google import genai
    from google.genai import types, errors

    if not os.environ.get("GEMINI_API_KEY"):
        os.environ["GEMINI_API_KEY"] = getpass("Cola a chave aqui: ")
    senha = ""
    while len(senha) < 6:
        senha = getpass("Cria uma palavra-passe para o ecrã (mínimo 6 caracteres): ").strip()

    drive.mount("/content/drive")
    os.makedirs(FICHEIROS, exist_ok=True)

    f_memoria = os.path.join(DRIVE, "MEMORY.md")
    if not os.path.exists(f_memoria):
        original = achar("MEM")
        if original:
            shutil.copy(original, f_memoria)
        else:
            open(f_memoria, "w", encoding="utf-8").close()

    atlas = criar_atlas(genai.Client(), types, errors, f_memoria, FICHEIROS)
    gr.close_all()
    app = construir(gr, atlas)
    print("\nNo ecrã entra com  utilizador: atlas  e a palavra-passe que criaste.\n")
    app.queue().launch(share=True, auth=("atlas", senha), inline=False, debug=True)
      
