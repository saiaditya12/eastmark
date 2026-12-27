"""Single source of truth for stock names, forums, tickers and search terms."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import re
import unicodedata

UTC = timezone.utc
DAY = timedelta(days=1)
MARKETS = {"HKEX": ("LIHKG", "HKD"), "KRX": ("Naver", "KRW")}


@dataclass(frozen=True)
class Stock:
    ticker: str
    name: str
    local: str
    aliases: tuple[str, ...]

    @property
    def market(self):
        return "HKEX" if self.ticker.endswith(".HK") else "KRX"

    @property
    def code(self):
        return self.ticker.split(".")[0]

    @property
    def terms(self):
        return (self.ticker, self.code, "$" + self.code, "$" + self.ticker,
                self.local, self.name, *self.aliases)

    def matches(self, text):
        text = unicodedata.normalize("NFKC", text).casefold()
        for term in self.terms:
            term = term.casefold()
            if not term.isascii():
                if term in text:
                    return True
            elif re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text):
                return True
        return False


STOCKS = [
    Stock("0700.HK", "Tencent Holdings", "騰訊", ("腾讯", "Tencent", "00700", "$TCEHY")),
    Stock("9988.HK", "Alibaba Group", "阿里巴巴", ("Alibaba", "09988", "$BABA")),
    Stock("0005.HK", "HSBC Holdings", "滙豐", ("HSBC", "匯豐", "汇丰", "00005")),
    Stock("3690.HK", "Meituan", "美團", ("美团", "03690")),
    Stock("1810.HK", "Xiaomi", "小米", ("01810",)),
    Stock("005930.KS", "Samsung Electronics", "삼성전자", ("삼전",)),
    Stock("000660.KS", "SK hynix", "SK하이닉스", ("하이닉스", "Hynix")),
    Stock("005380.KS", "Hyundai Motor", "현대차", ("현대자동차",)),
    Stock("000270.KS", "Kia", "기아", ("Kia Motors",)),
    Stock("373220.KS", "LG Energy Solution", "LG에너지솔루션", ("LG엔솔", "엘지에너지솔루션")),
]
UNIVERSE = {s.ticker: s for s in STOCKS}


def utc(value):
    """Reject ambiguous timestamps. Accept ISO with offset or Unix seconds/ms."""
    if isinstance(value, (float, int)):
        return datetime.fromtimestamp(value / 1000 if value > 1e11 else value, UTC)
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("Expected an offset-aware timestamp")
    return value.astimezone(UTC)


def iso(value):
    return utc(value).isoformat(timespec="microseconds").replace("+00:00", "Z")


def cutoff(day):
    # A common research snapshot after both regular closes. Use actual bar dates.
    return datetime.combine(date.fromisoformat(day), time(9), UTC)
