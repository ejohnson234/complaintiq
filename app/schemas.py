from pydantic import BaseModel


class Month(BaseModel):
    month: str
    volume: int
    cards: int
    deposits: int
    baseline: float | None
    delta: int | None
    annual: int | None


class Score(BaseModel):
    n: int
    mae: float
    rmse: float
    bias: float
    wape: float | None


class Evaluation(Score):
    model: str
    phase: str
    forecast: list[int]
    horizons: list[Score]


class Issue(BaseModel):
    issue: str
    total: int
    recent: int
    previous: int


class Overview(BaseModel):
    meta: dict
    issues: list[str]
    months: list[Month]
    ranking: list[Issue]
    total: int
    models: list[Evaluation]
    complete: bool


class Group(BaseModel):
    issue: str
    product: str
    company: str | None
    state: str | None
    total: int
    timely: int
    known: int


class Page(BaseModel):
    groups: list[Group]
    count: int
