"""`classifier_lien_parente` — correctif ROUGE (vérification indépendante, phase L5) : la première
version faisait retomber tout lien autre qu'enfant/conjoint/partenaire de PACS sur `"autre"` (60 %
dès le premier euro), y compris un frère/sœur ou un neveu/nièce alors que le référentiel charge et
vérifie leurs abattements et barèmes propres depuis la phase P3 — démontré sur un legs à une sœur
surtaxé de 23 656,00 € par cette confusion. Ce fichier couvre les deux relations que le
classificateur sait désormais reconnaître via le graphe (`parents_de`), qu'aucun des 9 cas du jeu de
référence n'exerce.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from devolu.adapters.memory.snapshot import ReferentielSnapshot
from devolu.domain.case.models import FamilyGraph, Legs, LienEnfant, Personne
from devolu.domain.resolvers.r3_fiscalite import calculer_droits, classifier_lien_parente

AS_OF = date(2026, 9, 15)
REFERENTIEL = ReferentielSnapshot()


def test_frere_soeur_reconnu_via_parent_commun() -> None:
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "sophie": Personne(ref="sophie", vivant=True),
        "grand_pere": Personne(ref="grand_pere", vivant=False),
    }
    liens_enfant = (
        LienEnfant(enfant="paul", parent="grand_pere"),
        LienEnfant(enfant="sophie", parent="grand_pere"),
    )
    graphe = FamilyGraph(personnes=personnes, liens_enfant=liens_enfant)
    assert classifier_lien_parente(graphe, "paul", "sophie") == "frere_soeur"


def test_neveu_niece_reconnu_via_parent_frere_ou_soeur() -> None:
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "sophie": Personne(ref="sophie", vivant=True),
        "grand_pere": Personne(ref="grand_pere", vivant=False),
        "leo": Personne(ref="leo", vivant=True),
    }
    liens_enfant = (
        LienEnfant(enfant="paul", parent="grand_pere"),
        LienEnfant(enfant="sophie", parent="grand_pere"),
        LienEnfant(enfant="leo", parent="sophie"),
    )
    graphe = FamilyGraph(personnes=personnes, liens_enfant=liens_enfant)
    assert classifier_lien_parente(graphe, "paul", "leo") == "neveu_niece"


def test_aucun_lien_de_sang_retombe_sur_autre() -> None:
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "marie": Personne(ref="marie", vivant=True),
    }
    graphe = FamilyGraph(personnes=personnes)
    assert classifier_lien_parente(graphe, "paul", "marie") == "autre"


def test_legs_a_une_soeur_taxe_au_bareme_freres_soeurs_pas_au_bareme_non_parents() -> None:
    """Reproduit le scénario qui a démontré le défaut : sans la détection, Sophie était taxée à
    60 % dès le premier euro (abattement 1 594 €) au lieu de 35 %/45 % (abattement 15 932 €,
    art. 779 et 777, Tableau II)."""
    personnes = {
        "paul": Personne(ref="paul", vivant=False),
        "sophie": Personne(ref="sophie", vivant=True),
        "grand_pere": Personne(ref="grand_pere", vivant=False),
    }
    liens_enfant = (
        LienEnfant(enfant="paul", parent="grand_pere"),
        LienEnfant(enfant="sophie", parent="grand_pere"),
    )
    legs = (Legs(consenti_par="paul", consenti_a="sophie", montant=Decimal("100000")),)
    graphe = FamilyGraph(personnes=personnes, liens_enfant=liens_enfant, legs=legs)

    fiscalite = calculer_droits(graphe, "paul", AS_OF, REFERENTIEL)
    (sophie,) = fiscalite.par_heritier
    assert sophie.lien_parente == "frere_soeur"

    # (100 000 - 15 932) x 35 % jusqu'à 24 430 €, puis 45 % au-delà (art. 777, Tableau II).
    taxable = Decimal("100000") - Decimal("15932")
    attendu = Decimal("24430") * Decimal("0.35") + (taxable - Decimal("24430")) * Decimal("0.45")
    assert sophie.droits_dus == attendu.quantize(Decimal("0.01"))
