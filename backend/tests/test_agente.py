import pytest

from astrofisica_ai.agent import DEMO_NOTE, DemoAgent, Runner, ask, citations
from astrofisica_ai.astro import calcular
from astrofisica_ai.pdftext import chunk_pages, clean_page
from astrofisica_ai.search import BM25, Index, expand_query, tokenize

CHUNKS = [
    dict(id="roriz2024:p1:0", paper="roriz2024", page=1, section="Abstract", title="four unevolved barium stars",
         text="We identified HD 15096 and HD 37792 as new barium dwarfs and confirmed HD 141804. The number of "
              "barium dwarfs from high-resolution spectroscopy increases to 71 objects. Carbon enhancement [C/Fe] "
              "ranges from +0.29 to +0.66 dex."),
    dict(id="yang2016:p1:0", paper="yang2016", page=1, section="Abstract", title="19 barium stars",
         text="We derived abundances of 19 barium stars from spectra of the 2.16 m telescope at Xinglong station. "
              "Median [Ba/Fe] is 0.54. Nine stars are strong Ba stars and ten are mild."),
    dict(id="escorza2017:p3:0", paper="escorza2017", page=3, section="Results", title="HR diagram barium stars",
         text="The mass distribution of barium giants peaks at 2.5 solar masses with a tail up to 4.5, using "
              "STAREVOL tracks and TGAS parallaxes."),
]


@pytest.fixture
def index():
    return Index(CHUNKS)


def test_tokenize_tira_acentos_e_stopwords():
    assert tokenize("As anãs de Bário, [C/Fe] = +0,29 dwarfs") == ["ana", "bario", "fe", "0.29", "dwarf"]


def test_glossario_traduz_termos():
    q = expand_query("Quantas anãs de bário foram confirmadas?")
    assert "dwarfs" in q and "barium" in q


def test_bm25_prefere_documento_com_termos_raros():
    b = BM25(["barium dwarf stars", "giant stars mass", "telescope Xinglong"])
    assert b.scores("Xinglong telescope").argmax() == 2


def test_busca_com_glossario_acha_o_artigo_certo(index):
    top = index.search("Quantas anãs de bário existem na literatura?", k=1, method="bm25+glossario")
    assert top[0]["paper"] == "roriz2024"
    top = index.search("distribuição de massas das gigantes", k=1, method="bm25+glossario")
    assert top[0]["paper"] == "escorza2017"


def test_busca_filtrada_por_artigo(index):
    hits = index.search("stars", method="bm25", paper="yang2016")
    assert hits and all(h["paper"] == "yang2016" for h in hits)


def test_runner_numera_trechos_sem_repetir(index):
    r = Runner(index, method="bm25+glossario")
    a = r.run("buscar", {"consulta": "barium dwarfs"})
    b = r.run("buscar", {"consulta": "barium dwarfs 71"})
    ids_a = {t["id"] for t in a["trechos"]}
    assert {t["id"] for t in b["trechos"]} == ids_a          # o mesmo trecho mantém o mesmo id
    assert len(r.steps) == 2


def test_citacoes_na_ordem_e_so_as_validas(index):
    r = Runner(index, method="bm25")
    r.run("buscar", {"consulta": "barium dwarfs 71 telescope Xinglong mass"})
    ids = list(r.sources)
    text = f"Resposta [{ids[1]}] e também [{ids[0]}, S99]."
    cits = citations(text, r.sources)
    assert [c["id"] for c in cits] == [ids[1], ids[0]]
    assert cits[0]["url"].startswith("https://arxiv.org/pdf/")


def test_agente_demo_responde_e_recusa(index):
    out = ask("Quantas anãs de bário foram identificadas por espectroscopia de alta resolução?", index,
              agent=DemoAgent())
    assert not out["refused"] and out["citations"] and out["fonte"] == "artigos"
    out = ask("Qual a temperatura de Betelgeuse?", index, agent=DemoAgent())
    assert out["answer"] == DEMO_NOTE and out["fonte"] == "geral"


def test_calculadora():
    assert calcular("raio", massa=1.0, logg=4.438)["resultado"] == pytest.approx(1.0)
    assert calcular("raio", massa=1.0, logg=4.0)["resultado"] == pytest.approx(1.656, abs=1e-3)
    assert calcular("distancia", paralaxe_mas=100)["resultado"] == pytest.approx(10.0)
    assert calcular("magnitude_absoluta", magnitude=10, distancia_pc=100)["resultado"] == pytest.approx(5.0)
    assert calcular("luminosidade", mbol=4.74)["resultado"] == pytest.approx(1.0)


def test_limpeza_e_trechos_por_pagina():
    raw = "a\nb\narXiv:2402.14709v2 [astro-ph.SR]\nThe abun-\ndance of barium is high.\nSecond line."
    assert clean_page(raw) == "The abundance of barium is high. Second line."
    pages = ["Intro. " + "Barium stars are peculiar. " * 80, "Results. " + "Mass is high. " * 10]
    ch = chunk_pages(pages, size=400, overlap=80)
    assert {c["page"] for c in ch} == {1, 2}
    assert all(len(c["text"]) <= 520 for c in ch)
