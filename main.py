class AtlasAI:
    def __init__(self):
        self.name = "ATLAS AI"
        self.language = "Português"
        self.active = True

    def introduce(self):
        print("Olá! Eu sou o ATLAS AI.")
        print("Estou a ser desenvolvido para ajudar,")
        print("analisar, organizar e executar tarefas.")

    def status(self):
        if self.active:
            print("Estado: ATIVO")
        else:
            print("Estado: INATIVO")


if __name__ == "__main__":
    atlas = AtlasAI()
    atlas.introduce()
    atlas.status()
