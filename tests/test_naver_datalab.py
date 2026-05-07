from __future__ import annotations

from src.tools.platforms.naver_datalab import parse_shopping_keywords, score_keywords


def test_parse_shopping_keywords():
    html = """
    <span class="title_cell">2026.04.30.(목)</span>
    <ul class="rank_list">
      <li class="list">
        <a href="/shoppingInsight/sKeyword.naver?keyword=%EC%9B%90%ED%94%BC%EC%8A%A4" class="list_area">
          <em class="num">1</em>
          <span class="title">원피스</span>
        </a>
      </li>
      <li class="list">
        <a href="/shoppingInsight/sKeyword.naver?keyword=%ED%8B%B0%EC%85%94%EC%B8%A0" class="list_area">
          <em class="num">2</em>
          <span class="title">티셔츠</span>
        </a>
      </li>
    </ul>
    """

    rows = parse_shopping_keywords(html)

    assert len(rows) == 2
    assert rows[0].keyword == "원피스"
    assert rows[0].rank == 1
    assert rows[0].ranked_date.isoformat() == "2026-04-30"


def test_score_keywords_rewards_repeated_recent_high_rank():
    rows = parse_shopping_keywords(
        """
        <span class="title_cell">2026.04.29.(수)</span>
        <ul class="rank_list">
          <li class="list"><a href="/shoppingInsight/sKeyword.naver?keyword=a" class="list_area"><em class="num">5</em><span class="title">원피스</span></a></li>
          <li class="list"><a href="/shoppingInsight/sKeyword.naver?keyword=b" class="list_area"><em class="num">1</em><span class="title">브랜드명</span></a></li>
        </ul>
        <span class="title_cell">2026.04.30.(목)</span>
        <ul class="rank_list">
          <li class="list"><a href="/shoppingInsight/sKeyword.naver?keyword=a" class="list_area"><em class="num">1</em><span class="title">원피스</span></a></li>
          <li class="list"><a href="/shoppingInsight/sKeyword.naver?keyword=c" class="list_area"><em class="num">2</em><span class="title">티셔츠</span></a></li>
        </ul>
        """
    )

    scored = score_keywords(rows, top_n=3)

    assert scored[0].keyword == "원피스"
    assert scored[0].appearances == 2
    assert scored[0].momentum == 4


def test_score_keywords_filters_brandish_terms_by_default():
    rows = parse_shopping_keywords(
        """
        <span class="title_cell">2026.04.30.(목)</span>
        <ul class="rank_list">
          <li class="list"><a href="/shoppingInsight/sKeyword.naver?keyword=a" class="list_area"><em class="num">1</em><span class="title">에고이스트</span></a></li>
          <li class="list"><a href="/shoppingInsight/sKeyword.naver?keyword=b" class="list_area"><em class="num">2</em><span class="title">원피스</span></a></li>
        </ul>
        """
    )

    assert [s.keyword for s in score_keywords(rows, top_n=5)] == ["원피스"]
    assert "에고이스트" in [s.keyword for s in score_keywords(rows, top_n=5, include_brandish=True)]
