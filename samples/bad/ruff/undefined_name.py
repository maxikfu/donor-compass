from datetime import datetime


def age_at(birth: date, index: date) -> int:
    return index.year - birth.year