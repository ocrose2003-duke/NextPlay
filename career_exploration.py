"""Find occupational neighbors without reference to an athlete's profile."""

from dataclasses import dataclass
import re

import numpy as np
from sklearn.preprocessing import normalize

from career_matching import CODE
from occupational_diversity import MODEL_DIR, load_fitted_occupation_model

JOB_ZONES = (2, 3, 4)
NEIGHBOR_COUNT = 4


@dataclass(frozen=True)
class SharedAttribute:
    name: str
    column: str
    anchor_rating: float
    neighbor_rating: float


@dataclass(frozen=True)
class RelatedOccupation:
    code: str
    attributes: tuple[SharedAttribute, ...]


def title_family(title):
    """Group catalog titles that mainly differ by a qualifier."""
    title = re.split(r"[,(]", title.casefold(), maxsplit=1)[0]
    words = re.findall(r"[a-z0-9]+", title)
    words = [word for word in words if word not in {"junior", "senior", "lead"}]
    return " ".join(words)


class CareerExploration:
    def __init__(self, careers, values, scaled, projected):
        self.codes = values.index.to_numpy()
        self.positions = {code: index for index, code in enumerate(self.codes)}
        self.columns = values.columns.to_numpy()
        self.ratings = values.to_numpy()
        self.scaled = scaled
        self.spaces = {"pca": normalize(projected), "standardized": normalize(scaled)}
        catalog = careers.set_index(CODE).loc[self.codes]
        self.eligible = catalog["Job Zone"].isin(JOB_ZONES).to_numpy()
        self.families = [title_family(title) for title in catalog["Title"]]

    @classmethod
    def load(cls, careers, directory=MODEL_DIR):
        values, bundle = load_fitted_occupation_model(careers, directory)
        scaled = bundle["scaler"].transform(values)
        return cls(careers, values, scaled, bundle["pca"].transform(scaled))

    def _shared_attributes(self, anchor, neighbor):
        left, right = self.ratings[[anchor, neighbor]]
        common = (np.minimum(left, right) >= 3.25) & (np.abs(left - right) <= .75)
        distinctive = np.minimum(self.scaled[anchor], self.scaled[neighbor])
        order = np.argsort(-distinctive, kind="stable")
        attributes = {}
        for index in order[common[order]]:
            column = self.columns[index]
            name = column.split(": ", 1)[1]
            attributes.setdefault(name.casefold(), SharedAttribute(name, column, float(left[index]), float(right[index])))
            if len(attributes) == 3:
                break
        return tuple(attributes.values())

    def neighbors(self, code, *, excluded=(), representation="pca"):
        """Return up to four eligible roles when at least three can be explained."""
        anchor = self.positions.get(code)
        if anchor is None or not self.eligible[anchor]:
            return ()
        vectors = self.spaces[representation]
        if not vectors[anchor].any():
            return ()
        scores = vectors @ vectors[anchor]
        order = np.argsort(-scores, kind="stable")
        seen = {self.families[anchor]}
        hidden = set(excluded)
        neighbors = []
        for index in order:
            family, candidate = self.families[index], self.codes[index]
            if not self.eligible[index] or candidate in hidden or family in seen or scores[index] <= 0:
                continue
            attributes = self._shared_attributes(anchor, index)
            if attributes:
                neighbors.append(RelatedOccupation(candidate, attributes))
                seen.add(family)
            if len(neighbors) == NEIGHBOR_COUNT:
                break
        return tuple(neighbors) if len(neighbors) >= 3 else ()
