"""Le rédacteur — rédige **à partir des `LigneCalcul` uniquement, jamais du cas** (CLAUDE.md :
« chaque montant remonte à un article de loi versionné »). Le LLM ne calcule rien ici : chaque
montant qu'il peut employer préexiste déjà dans une `LigneCalcul` produite par un résolveur ; le
citateur (`agents/nodes/citator.py`) vérifie ensuite que le texte produit ne contient aucun montant
qui n'y figure pas, et supprime toute phrase qui y contreviendrait.

Aucun garde-fou `adapters.llm.guards` ici : contrairement aux relances de l'agent adverse ou de
l'élicitor (qui interpolent une `Ref` brute dans un gabarit), les fragments assemblés dans
`_formater_ligne` proviennent tous de `LigneCalcul`, un type produit uniquement par les résolveurs
à partir de `Ref`, `Decimal` et de codes d'article déjà connus sûrs (décision D5) — jamais d'un
champ saisi librement par l'utilisateur.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from devolu.agents.state import SimulationState, fiscalite_de, liquidation_de
from devolu.domain.libelles import article_lisible, euros
from devolu.domain.trace import LigneCalcul
from devolu.ports.llm import LLMRouter

_GABARIT_REDACTION = (
    "Tu rédiges, en français, une explication claire et neutre du résultat d'une simulation de "
    "succession, à destination de la personne qui l'a demandée. N'utilise que les faits "
    "ci-dessous, n'invente aucun montant ni aucune règle qui n'y figure pas, et ne donne aucun "
    "conseil juridique (ce n'est pas un acte notarié). Chaque ligne est un fait déjà calculé, "
    "sourcé par son article :\n\n{faits}\n\n"
    "Rédige un paragraphe de synthèse, puis un court paragraphe par bénéficiaire si plusieurs "
    "personnes sont concernées. Écris du texte brut, sans aucune mise en forme Markdown (ni "
    "titre, ni gras, ni liste à puces) : des paragraphes séparés par une ligne vide. Recopie "
    "chaque montant exactement tel qu'il est écrit ci-dessus."
)


def lignes_disponibles(state: SimulationState) -> tuple[LigneCalcul, ...]:
    """Toutes les `LigneCalcul` produites jusqu'ici — partagé avec `agents/nodes/citator.py`, qui
    en a besoin pour vérifier le texte plutôt que pour en produire un nouveau."""
    lignes: list[LigneCalcul] = []
    liquidation = liquidation_de(state)
    if liquidation is not None:
        lignes.extend(liquidation.lignes)
    fiscalite = fiscalite_de(state)
    if fiscalite is not None:
        lignes.extend(fiscalite.lignes)
        for droits in fiscalite.par_heritier:
            lignes.extend(droits.lignes)
    return tuple(lignes)


def _formater_ligne(ligne: LigneCalcul) -> str:
    return f"- {ligne.libelle} : {euros(ligne.montant)} € ({article_lisible(ligne.article)})"


def montants_de_synthese(state: SimulationState) -> tuple[tuple[str, Decimal], ...]:
    """Les résultats que la trace ne porte sur aucune ligne propre — part taxable et droits dus de
    chaque bénéficiaire, total — mais que le rapport doit pouvoir citer : sans eux, la phrase la
    plus utile (« Alice doit 15 694,35 € ») était toujours supprimée par le citateur, et le LLM
    n'avait que des bornes de tranche à citer. Valeurs du moteur, jamais recalculées ici."""
    fiscalite = fiscalite_de(state)
    if fiscalite is None:
        return ()
    faits: list[tuple[str, Decimal]] = []
    for droits in fiscalite.par_heritier:
        faits.append((f"Part taxable de {droits.heritier_ref}", droits.part_taxable))
        faits.append((f"Droits dus par {droits.heritier_ref}", droits.droits_dus))
    faits.append(("Total des droits de succession", fiscalite.total))
    return tuple(faits)


def _formater_faits(lignes: Sequence[LigneCalcul], synthese: Sequence[tuple[str, Decimal]]) -> str:
    if not lignes:
        return "aucun montant n'a pu être calculé pour ce cas."
    detail = [_formater_ligne(ligne) for ligne in lignes]
    resultats = [f"- {libelle} : {euros(montant)} €" for libelle, montant in synthese]
    return "\n".join([*detail, "", "Résultats :", *resultats])


def redactor(state: SimulationState, llm: LLMRouter) -> SimulationState:
    lignes = lignes_disponibles(state)
    prompt = _GABARIT_REDACTION.format(faits=_formater_faits(lignes, montants_de_synthese(state)))
    brouillon = llm.completion(alias="strong", prompt=prompt)
    return {**state, "brouillon": brouillon}
