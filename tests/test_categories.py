from app import main
from app.categories import CATEGORIES, suggestions


def test_categories_are_exactly_the_five():
    assert set(CATEGORIES) == {"online-store", "software", "services", "hospitality", "other"}


def test_every_category_has_valid_topics_and_a_tone():
    for key, cat in CATEGORIES.items():
        assert cat.label and cat.tone, key
        assert 3 <= len(cat.topics) <= 6, key
        for slug, about in cat.topics.items():
            assert main.TOPIC_SLUG.match(slug) and slug != "other", slug
            assert 0 < len(about) <= 300, slug


def test_suggestions_follow_the_category():
    s = suggestions("online-store")
    assert "shipping" in s["topics"] and s["tone"] == CATEGORIES["online-store"].tone


def test_unknown_category_falls_back_to_other():
    assert suggestions("boats") == suggestions("other")
