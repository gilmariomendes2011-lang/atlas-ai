import os, sys, shutil, time, unicodedata

PASTA = "/content/atlas-ai"
DRIVE = "/content/drive/MyDrive/atlas-memoria"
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

    # A memoria vive no Drive. Na primeira vez copia a do repositorio.
    f_memoria = os.path.join(DRIVE, "MEMORY.md")
    if not os.path.exists(f_memoria):
        original = achar("MEM")
        if original:
            shutil.copy(original, f_memoria)
        else:
            with open(f_memoria, "w", encoding="utf-8") as f:
                f.write("")

    sistema = (
        "Tu és o ATLAS AI. Responde sempre em português.\n\n"
        "## INSTRUÇÕES\n" + ler(achar("AGENT")) + "\n\n"
        "## MEMÓRIA\n" + ler(f_memoria)
    )

    client = genai.Client()
    chat = client.chats.create(
        model=MODELO,
        config=types.GenerateContentConfig(system_instruction=sistema),
    )

    def perguntar(texto):
        for tentativa in range(4):
            try:
                return chat.send_message(texto).text
            except errors.ServerError:
                time.sleep(3 * (tentativa + 1))
        return "O Gemini está ocupado. Tenta outra vez daqui a pouco."

    atlas = AtlasAI()
    atlas.introduce()
    atlas.status()
    print("\nMemória guardada no Drive:", f_memoria)
    print("Comandos: 'lembrar: ...' guarda uma nota | 'memoria' mostra as notas | 'sair' termina.\n")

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
            print("Atlas:", perguntar("Nota nova guardada na tua memória: " + nota + ". Confirma numa frase curta."), "\n")
            continue
        print("Atlas:", perguntar(texto), "\n")
