"""English word lists from the supplied prototype, extended for HK and KR."""
import re
import math
import unicodedata

POSITIVE = {
    "rally": 2, "rallies": 2, "surge": 2, "surges": 2, "soar": 2, "jump": 1,
    "jumps": 1, "gain": 1, "gains": 1, "rise": 1, "rises": 1, "rose": 1,
    "climb": 1, "climbs": 1, "rebound": 2, "recovery": 1, "bullish": 2,
    "optimism": 1, "optimistic": 1, "growth": 1, "profit": 1, "beat": 1,
    "beats": 1, "strong": 1, "record high": 2, "stimulus": 1, "easing": 1,
    "rate cut": 1, "upgrade": 1, "upgraded": 1, "buyback": 1, "dividend": 1,
    "outperform": 2, "momentum": 1, "boost": 1, "boosts": 1, "advance": 1,
    "advances": 1, "higher": 1, "best": 1, "breakthrough": 2,
}
NEGATIVE = {
    "fall": 1, "falls": 1, "fell": 1, "drop": 1, "drops": 1, "plunge": 2,
    "plunges": 2, "slump": 2, "decline": 1, "declines": 1, "loss": 1,
    "losses": 1, "bearish": 2, "selloff": 2, "sell-off": 2, "crash": 3,
    "fear": 1, "fears": 1, "concern": 1, "concerns": 1, "weak": 1,
    "slowdown": 1, "recession": 2, "tariff": 1, "tariffs": 1, "sanction": 1,
    "sanctions": 1, "downgrade": 1, "downgraded": 1, "miss": 1, "misses": 1,
    "warning": 1, "risk": 1, "risks": 1, "tumble": 2, "tumbles": 2,
    "slide": 1, "slides": 1, "lower": 1, "worst": 1, "crisis": 2,
    "default": 2, "layoffs": 1, "probe": 1, "crackdown": 2,
}

POSITIVE.update(dict.fromkeys("""
利好 看好 看漲 上升 上漲 上涨 大升 大漲 大涨 暴升 反彈 反弹 強勁 强劲 創新高 创新高
增長 增长 盈利 盈喜 勁升 破頂 買入 买入 回購 回购 好消息
상승 급등 호재 강세 반등 증가 돌파 호실적 흑자 성장 기대감 신고가 매수 상향 개선 대박
""".split(), 1))
NEGATIVE.update(dict.fromkeys("""
利淡 利空 看淡 看跌 下跌 大跌 暴跌 急跌 跌破 下滑 轉弱 亏损 虧損 盈警
衰退 蝕錢 沽出 減持 减持 風險 风险 壞消息
하락 급락 악재 약세 감소 적자 실망 매도 폭락 부진 우려 하향 위기 손실 둔화
""".split(), 1))
WEIGHTS = {**POSITIVE, **{w: -k for w, k in NEGATIVE.items()}}
PATTERN = re.compile("|".join(
    (r"(?<![a-z])" + re.escape(w) + r"(?![a-z])") if w.isascii() else re.escape(w)
    for w in sorted(WEIGHTS, key=len, reverse=True)
))
NEGATION = re.compile(r"(?:\b(?:not|no|never|isn't|wasn't)\s+(?:very\s+)?|唔|不|沒有|没有|안\s*)$")


def score(text):
    """Return a bounded tone score and the matched terms for review."""
    text = unicodedata.normalize("NFKC", text).casefold()
    total, terms = 0, []
    for hit in PATTERN.finditer(text):
        term = hit.group()
        sign = -1 if NEGATION.search(text[:hit.start()]) else 1
        total += sign * WEIGHTS[term]
        terms.append(("!" if sign < 0 else "") + term)
    return round(math.tanh(total / 3), 6), terms
