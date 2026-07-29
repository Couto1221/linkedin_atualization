"""Testes unitários das regras de movimentação, correção e ambiguidade."""

from __future__ import annotations

from datetime import date
import unittest

from movimentos import Snapshot, comparar_snapshots, interpretar_data_linkedin, normalizar_texto, normalizar_url_linkedin, pontuar_correspondencia


def perfil(nome="Maria", chave="https://www.linkedin.com/in/maria"):
    return {"chave_perfil": chave, "nome": nome}


def vinculo(empresa="Empresa X", company_id="1", cargo="Gerente", inicio="Jan 2024", fim="Present", tipo="Full-time"):
    inicio_d = interpretar_data_linkedin(inicio)
    fim_d = interpretar_data_linkedin(fim)
    return {
        "chave_perfil": "https://www.linkedin.com/in/maria",
        "nome": "Maria",
        "empresa": empresa,
        "empresa_normalizada": normalizar_texto(empresa),
        "company_id": company_id,
        "chave_empresa": f"ID|{company_id}" if company_id else f"NOME|{normalizar_texto(empresa)}",
        "cargo": cargo,
        "cargo_normalizado": normalizar_texto(cargo),
        "inicio_bruto": inicio,
        "inicio_token": inicio_d.token,
        "inicio_data": inicio_d.data_representativa,
        "inicio_precisao": inicio_d.precisao,
        "inicio_rotulo": inicio_d.rotulo,
        "fim_bruto": fim,
        "fim_token": fim_d.token,
        "fim_data": fim_d.data_representativa,
        "fim_precisao": fim_d.precisao,
        "fim_rotulo": fim_d.rotulo,
        "is_atual": fim_d.estado == "Atual",
        "tipo_bruto": tipo,
        "tipo": tipo,
        "tipo_normalizado": normalizar_texto(tipo),
        "elegivel_matching": True,
    }


def snapshot(data_snapshot, perfis, vinculos):
    return Snapshot(data_snapshot, None, "", perfis, vinculos, [])


class RegrasBasicasTest(unittest.TestCase):
    def comparar(self, antigos, novos, perfis_ant=None, perfis_atuais=None):
        pa = perfis_ant if perfis_ant is not None else [perfil()]
        pn = perfis_atuais if perfis_atuais is not None else [perfil()]
        _, eventos = comparar_snapshots(snapshot(date(2026, 6, 30), pa, antigos), snapshot(date(2026, 7, 31), pn, novos))
        return eventos

    def tipos(self, eventos):
        return [evento["tipo_ocorrencia"] for evento in eventos]

    def test_normalizacao(self):
        self.assertEqual(normalizar_texto("  Empresa  X \n"), "EMPRESA X")
        self.assertEqual(normalizar_url_linkedin("http://linkedin.com/in/Maria/?trk=abc"), "https://www.linkedin.com/in/maria")

    def test_data_pt_br(self):
        self.assertEqual(interpretar_data_linkedin("Dec 2025").rotulo, "dez/2025")
        self.assertEqual(interpretar_data_linkedin("2020").precisao, "Ano")
        self.assertEqual(interpretar_data_linkedin("Present").rotulo, "Atual")

    def test_vinculo_inalterado(self):
        self.assertEqual(self.comparar([vinculo()], [vinculo()]), [])

    def test_correcao_nome_mesmo_company_id(self):
        eventos = self.comparar([vinculo("Empresa X Ltda.")], [vinculo("Empresa X")])
        self.assertIn("Correção do nome da empresa", self.tipos(eventos))
        self.assertNotIn("Mudança de empresa", self.tipos(eventos))

    def test_alteracao_de_cargo(self):
        eventos = self.comparar([vinculo(cargo="Gerente")], [vinculo(cargo="Diretora")])
        self.assertEqual(self.tipos(eventos), ["Alteração de cargo"])

    def test_termino(self):
        eventos = self.comparar([vinculo(fim="Present")], [vinculo(fim="Jul 2026")])
        self.assertIn("Término de vínculo", self.tipos(eventos))

    def test_reabertura(self):
        eventos = self.comparar([vinculo(fim="Jun 2026")], [vinculo(fim="Present")])
        self.assertIn("Reabertura de vínculo", self.tipos(eventos))

    def test_novo_vinculo_concorrente(self):
        novo = vinculo(empresa="Empresa Y", company_id="2", cargo="Conselheira", inicio="Jul 2026")
        eventos = self.comparar([vinculo()], [vinculo(), novo])
        self.assertIn("Início de vínculo", self.tipos(eventos))

    def test_vinculo_historico_incluido(self):
        novo = vinculo(empresa="Empresa Y", company_id="2", inicio="Jan 2020", fim="Dec 2021")
        eventos = self.comparar([vinculo()], [vinculo(), novo])
        self.assertIn("Vínculo incluído no histórico", self.tipos(eventos))

    def test_vinculo_removido_nao_e_termino(self):
        removido = vinculo(empresa="Empresa Y", company_id="2", inicio="Jan 2020", fim="Dec 2021")
        eventos = self.comparar([vinculo(), removido], [vinculo()])
        self.assertIn("Vínculo removido do histórico", self.tipos(eventos))
        self.assertNotIn("Término de vínculo", self.tipos(eventos))

    def test_novo_perfil_nao_gera_evento(self):
        maria = perfil()
        jose = perfil("José", "https://www.linkedin.com/in/jose")
        novo = vinculo()
        novo["chave_perfil"] = jose["chave_perfil"]
        novo["nome"] = "José"
        eventos = self.comparar([], [novo], perfis_ant=[maria], perfis_atuais=[maria, jose])
        self.assertEqual(eventos, [])

    def test_perfil_ausente_nao_gera_evento(self):
        eventos = self.comparar([vinculo()], [], perfis_ant=[perfil()], perfis_atuais=[])
        self.assertEqual(eventos, [])

    def test_id_adicionado_sem_movimento(self):
        eventos = self.comparar([vinculo(company_id="")], [vinculo(company_id="1")])
        self.assertIn("Correção do identificador da empresa", self.tipos(eventos))
        self.assertNotIn("Mudança de empresa", self.tipos(eventos))

    def test_company_ids_diferentes_nao_casam(self):
        self.assertIsNone(pontuar_correspondencia(vinculo(company_id="1"), vinculo(company_id="2")))

    def test_ambiguidade_nao_inventa_movimento(self):
        antigos = [vinculo(cargo="Conselheira"), vinculo(cargo="Conselheira")]
        novos = [vinculo(cargo="Conselheira"), vinculo(cargo="Conselheira")]
        eventos = self.comparar(antigos, novos)
        self.assertIn("Correspondência ambígua", self.tipos(eventos))
        self.assertTrue(all(not evento["is_movimentacao"] for evento in eventos))


if __name__ == "__main__":
    unittest.main(verbosity=2)
