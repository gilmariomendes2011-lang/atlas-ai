import os, sys, shutil, time, unicodedata
from datetime import datetime, timezone, timedelta

PASTA = "/content/atlas-ai"
DRIVE = "/content/drive/MyDrive/atlas-memoria"
FICHEIROS = DRIVE + "/ficheiros"
MODELO = "gemini-3.5-flash"


def achar(prefixo):
    # acha AGENTS.md / MEMORY.md mesmo que o nome venha em portugues
    for nome in sorted(os.listdir(PASTA)):
        base = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().upper()
        if base.startswith(prefixo) and base.endswith(".MD"):
            return os.path.join(PASTA, nome)
    return None


def ler(caminho):
    if not caminho or not os.path.exists(caminho):
        return ""
    with open(caminho, encoding="utf-8") as f:
        return f.read()


def nome_seguro(nome):
    nome = os.path.basename(str(nome).strip().replace("\\", "/"))
    nome = "".join(c for c in nome if c.isalnum() or c in "._- ").strip(" .")
    if not nome:
        nome = "ficheiro"
    if not nome.lower().endswith((".txt", ".md", ".html")):
        nome += ".txt"
    return nome


def iniciar():
    from getpass import getpass
    from google.colab import drive
    from google import genai
    from google.genai import types, errors

    if PASTA not in sys.path:
        sys.path.insert(0, PASTA)
    os.chdir(PASTA)
    from main import AtlasAI

    if not os.environ.get("GEMINI_API_KEY"):
        os.environ["GEMINI_API_KEY"] = getpass("Cola a chave aqui: ")

    drive.mount("/content/drive")
    os.makedirs(DRIVE, exist_ok=True)
    os.makedirs(FICHEIROS, exist_ok=True)

    # A memoria vive no Drive. Na primeira vez copia a do repositorio.
    f_memoria = os.path.join(DRIVE, "MEMORY.md")
    if not os.path.exists(f_memoria):
        original = achar("MEM")
        if original:
            shutil.copy(original, f_memoria)
        else:
            with open(f_memoria, "w", encoding="utf-8") as f:
                f.write("")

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
        if "AIza" in nota:
            return "Isto parece uma chave de API. Não guardei."
        if nota.lower() in ler(f_memoria).lower():
            return "Esta nota já existe na memória."
        with open(f_memoria, "a", encoding="utf-8") as f:
            f.write("\n- " + nota)
        print("   [Atlas guardou na memória:", nota + "]")
        return "Nota guardada."

    def data_hora() -> str:
        """Devolve a data e a hora atuais em Angola (Luanda)."""
        agora = datetime.now(timezone(timedelta(hours=1)))
        return agora.strftime("%d/%m/%Y %H:%M")

    def guardar_ficheiro(nome: str, conteudo: str) -> str:
        """Cria um ficheiro (plano, lista, rascunho em .txt ou .md, ou um site em .html) no Drive.

        Pede sempre autorização ao utilizador antes de guardar.
        Nunca substitui um ficheiro que já existe.

        Args:
            nome: Nome do ficheiro, por exemplo plano-site.md ou loja.html
            conteudo: O texto completo do ficheiro.
        """
        if "AIza" in conteudo:
            return "O texto parece conter uma chave de API. Não guardei."
        if len(conteudo) > 50000:
            return "Ficheiro demasiado grande. Não guardei."
        nome = nome_seguro(nome)
        resp = input("\n   [Atlas quer criar '" + nome + "' (" + str(len(conteudo)) +
                     " caracteres). Autorizas? sim/não]: ").strip().lower()
        if resp not in ("sim", "s"):
            return "O utilizador não autorizou. Não guardei."
        base, ext = os.path.splitext(nome)
        caminho = os.path.join(FICHEIROS, nome)
        n = 2
        while os.path.exists(caminho):
            caminho = os.path.join(FICHEIROS, base + "_" + str(n) + ext)
            n += 1
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(conteudo)
        print("   [Ficheiro guardado:", os.path.basename(caminho) + "]")
        return "Ficheiro guardado como " + os.path.basename(caminho) + "."

    def listar_ficheiros() -> str:
        """Lista os ficheiros que o Atlas já criou na pasta do Drive."""
        nomes = sorted(os.listdir(FICHEIROS))
        return "\n".join(nomes) if nomes else "Ainda não há ficheiros."

    def ler_ficheiro(nome: str) -> str:
        """Lê um ficheiro que o Atlas criou antes (usa listar_ficheiros para ver os nomes).

        Args:
            nome: Nome exato do ficheiro.
        """
        caminho = os.path.join(FICHEIROS, os.path.basename(str(nome).strip()))
        if not os.path.isfile(caminho):
            return "Esse ficheiro não existe."
        return ler(caminho)[:8000]

    def mostrar_site(nome: str) -> str:
        """Mostra no ecrã do Colab um site .html que o Atlas guardou antes.

        Args:
            nome: Nome exato do ficheiro .html (usa listar_ficheiros para ver os nomes).
        """
        from IPython.display import HTML, display
        import html as _html
        caminho = os.path.join(FICHEIROS, os.path.basename(str(nome).strip()))
        if not os.path.isfile(caminho) or not caminho.lower().endswith(".html"):
            return "Esse site não existe."
        pagina = _html.escape(ler(caminho), quote=True)
        display(HTML(
            '<iframe sandbox="allow-scripts" srcdoc="' + pagina + '" width="100%" height="520" '
            'style="border:1px solid #888;background:#fff"></iframe>'
        ))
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
        "Quando o utilizador pedir um plano, lista ou texto para guardar, usa guardar_ficheiro: "
        "a ferramenta pede autorização ao utilizador, e se ele disser não, aceita e não insistas. "
        "Quando o utilizador pedir um site, escreve uma página completa num único ficheiro .html "
        "(CSS dentro de <style>, sem bibliotecas externas, boa no telemóvel, em português), "
        "guarda com guardar_ficheiro e, se foi autorizado, chama mostrar_site para ele a ver."
    )

    client = genai.Client()
    config = types.GenerateContentConfig(
        system_instruction=sistema,
        tools=[guardar_nota, data_hora, guardar_ficheiro, listar_ficheiros, ler_ficheiro, mostrar_site],
    )
    historico = []

    def perguntar(texto):
        historico.append(types.Content(role="user", parts=[types.Part(text=texto)]))
        for tentativa in range(4):
            try:
                resp = client.models.generate_content(
                    model=MODELO, contents=historico, config=config
                )
                resposta = resp.text or "(sem resposta)"
                historico.append(types.Content(role="model", parts=[types.Part(text=resposta)]))
                return resposta
            except errors.ServerError:
                time.sleep(3 * (tentativa + 1))
        historico.pop()
        return "O Gemini está ocupado. Tenta outra vez daqui a pouco."

    atlas = AtlasAI()
    atlas.introduce()
    atlas.status()
    print("\nMemória guardada no Drive:", f_memoria)
    print("Comandos: 'lembrar: ...' guarda uma nota | 'memoria' mostra as notas | 'sair' termina.")
    print("O Atlas também guarda notas sozinho quando disseres algo importante.\n")

    while True:
        texto = input("Tu: ").strip()
        if not texto:
            continue
        if texto.lower() == "sair":
            print("Atlas: Até já!")
            break
        if texto.lower() == "memoria":
            print(ler(f_memoria) or "(vazia)", "\n")
            continue
        if texto.lower().startswith("lembrar:"):
            nota = texto[8:].strip()
            with open(f_memoria, "a", encoding="utf-8") as f:
                f.write("\n- " + nota)
            historico.append(types.Content(role="user", parts=[types.Part(text="Guarda na memória: " + nota)]))
            historico.append(types.Content(role="model", parts=[types.Part(text="Guardado.")]))
            print("Atlas: Guardei na memória.\n")
            continue
        print("Atlas:", perguntar(texto), "\n")
