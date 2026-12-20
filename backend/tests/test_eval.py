import re

from eval.run import QUESTIONS, check_answer


def test_perguntas_bem_formadas():
    ids = [q["id"] for q in QUESTIONS]
    assert len(ids) == len(set(ids)) >= 30
    for q in QUESTIONS:
        for p in q["deve_conter"]:
            re.compile(p)
        if q["tipo"] == "fora_do_tema":
            assert not q["artigos"] and not q["deve_conter"]
        elif q["tipo"] == "geral":
            assert not q["artigos"] and q["deve_conter"]
        elif q["tipo"] != "calculo":
            assert q["artigos"] and q["deve_conter"]


def test_conferencia_aceita_virgula_decimal_e_maiusculas():
    assert check_answer("O [C/Fe] vai de +0,29 a +0,66 dex [S1].", ["0[.,]29", "0[.,]66"])
    assert check_answer("Foram usados os modelos Monash e FRUITY.", ["monash", "fruity"])
    assert not check_answer("Foram usados os modelos Monash.", ["monash", "fruity"])
    assert check_answer("O raio é de 1,66 R☉.", ["1[.,]6[56]"])
