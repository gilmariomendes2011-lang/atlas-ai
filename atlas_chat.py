import os, sys, shutil, time, unicodedata
from datetime import datetime, timezone, timedelta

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

    sistema = (
        "Tu és o ATLAS AI. Responde sempre em português.\n\n"
        "## INSTRUÇÕES\n" + ler(achar("AGENT")) + "\n\n"
        "## MEMÓRIA\n" + ler(f_memoria) + "\n\n"
        "## FERRAMENTAS\n"
        "Tens duas ferramentas: guardar_nota e data_hora. "
        "Usa guardar_nota por iniciativa própria, sem pedir licença, quando o utilizador "
        "disser algo importante e duradouro sobre si (nome, preferências, projetos). "
        "Não guardes conversa banal nem o que já está na memória. "
        "Nunca guardes senhas ou chaves. Depois de guardar, confirma numa frase curta."
    )

    client = genai.Client()
    config = types.GenerateContentConfig(
        system_instruction=sistema,
        tools=[guardar_nota, data_hora],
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
