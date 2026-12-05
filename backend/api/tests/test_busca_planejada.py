from app.config import Settings
from app.models import PlanoBusca
from app.rag import RagService
from app.schemas import Source

PLANO = PlanoBusca(
    normas=("lc:87",), artigos=(("lc:87", "12"),), consultas=("fato gerador do ICMS",)
)


def fonte(texto, score=0.8):
    return Source(id=texto, text=texto, source="Fonte", score=score)


class Store:
    def __init__(self, score_artigo=0.8):
        self.consultas, self.normas, self.artigos = [], [], []
        self.score_artigo = score_artigo

    def ensure_collection(self):
        pass

    def count(self):
        return 1

    def search_norms(self, vetor, chaves):
        if not chaves:
            return [], []
        self.normas.append(list(chaves))
        # lc:999 ausente na base: a do plano não pode virar aviso.
        return [fonte(f"norma {c}") for c in chaves], ["lc:999"]

    def search_articles(self, vetor, pares):
        if not pares:
            return []
        self.artigos.append(list(pares))
        return [fonte(f"artigo {n} {a}", self.score_artigo) for n, a in pares]

    def search(self, vetor, pergunta):
        self.consultas.append(pergunta)
        return [fonte(f"{pergunta} 1")]

    def close(self):
        pass


class Modelos:
    def __init__(self, plano=PLANO, respostas=("Resposta [1]",)):
        self.plano = plano
        self.respostas = list(respostas)
        self.chamadas_plano = 0
        self.fontes = self.ausentes = None

    def embed_question(self, pergunta):
        return [1.0]

    def plano_busca(self, pergunta):
        self.chamadas_plano += 1
        return self.plano

    def answer(self, pergunta, fontes, ausentes=()):
        self.fontes, self.ausentes = fontes, list(ausentes)
        return self.respostas.pop(0) if len(self.respostas) > 1 else self.respostas[0]

    def check_models(self):
        pass

    def close(self):
        pass


def consultar(pergunta, store=None, modelos=None, **settings):
    store, modelos = store or Store(), modelos or Modelos()
    settings = {"reranker_url": None, "busca_planejada": True} | settings
    resposta = RagService(Settings(**settings), store, modelos).query(pergunta)
    return resposta, store, modelos


def test_plano_entra_nos_candidatos_sem_virar_citado():
    _, store, modelos = consultar("Quando o ICMS incide?")
    assert modelos.chamadas_plano == 1
    assert store.normas == [["lc:87"]] and store.artigos == [[("lc:87", "12")]]
    assert sorted(store.consultas) == ["Quando o ICMS incide?", "fato gerador do ICMS"]
    textos = [f.text for f in modelos.fontes]
    assert "norma lc:87" in textos and "fato gerador do ICMS 1" in textos


def test_plano_nao_gera_aviso_de_norma_ausente():
    _, store, modelos = consultar("Quando o ICMS incide?")
    assert store.normas == [["lc:87"]]  # o store devolveu lc:999 como ausente
    assert modelos.ausentes == []


def test_plano_nao_roda_com_norma_citada():
    _, _, modelos = consultar("O que diz a LC 87 sobre importação?")
    assert modelos.chamadas_plano == 0
    _, _, modelos = consultar("O que diz o art. 12 da LC 87?")
    assert modelos.chamadas_plano == 0


def test_flag_desligada_nao_chama_plano_nem_exige_prompt(monkeypatch):
    _, store, modelos = consultar("Quando o ICMS incide?", busca_planejada=False)
    assert modelos.chamadas_plano == 0 and store.normas == []

    carregados = []
    monkeypatch.setattr("app.rag.load_prompt", lambda nome, **_: carregados.append(nome))
    for ligada in (False, True):
        carregados.clear()
        settings = Settings(reranker_url=None, busca_planejada=ligada)
        RagService(settings, Store(), Modelos()).ready()
        assert ("rag/plano-busca" in carregados) is ligada


def test_artigo_planejado_abaixo_do_limiar_sai():
    def textos(score):
        _, _, modelos = consultar(
            "Quando o ICMS incide?", Store(score_artigo=score), score_threshold=0.5
        )
        return [f.text for f in modelos.fontes]

    assert "artigo lc:87 12" in textos(0.8)
    assert "artigo lc:87 12" not in textos(0.3)


def test_segunda_busca_reaproveita_o_plano():
    modelos = Modelos(respostas=("Os documentos não tratam disso.", "Resposta [1]"))
    resposta, store, modelos = consultar(
        "Quando o ICMS incide?",
        modelos=modelos,
        guardrails_texto=True,
        retry_recusa=True,
    )
    assert modelos.chamadas_plano == 1
    assert store.normas == [["lc:87"], ["lc:87"]]
    assert resposta.status == "answered"


def test_sem_reranker_a_busca_da_pergunta_vem_antes_do_plano():
    _, _, modelos = consultar("Quando o ICMS incide?")
    assert modelos.fontes[0].text == "Quando o ICMS incide? 1"


class RerankerEspiao:
    def __init__(self):
        self.reforcados = None

    def reordenar(self, pergunta, fontes, reforcados=frozenset()):
        self.reforcados = set(reforcados)
        return fontes

    def close(self):
        pass


def test_reforco_vai_so_para_trechos_das_normas_e_artigos_do_plano():
    servico = RagService(Settings(reranker_url=None, busca_planejada=True), Store(), Modelos())
    servico.reranker = RerankerEspiao()
    servico.query("Quando o ICMS incide?")
    assert servico.reranker.reforcados == {"norma lc:87", "artigo lc:87 12"}
