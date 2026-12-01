from src.search_routing import assess_idea, recommend_online_search


def test_vague_idea_requests_more_detail_without_recommending_online_search() -> None:
    assessment = assess_idea("smart farming")

    routing = recommend_online_search("smart farming", (), assessment)

    assert assessment["specificity"] == "needs_detail"
    assert routing == {
        "search_online": False,
        "reason": "idea_needs_detail",
        "local_confidence": "unknown",
    }


def test_consensus_local_match_avoids_online_search_for_specific_query() -> None:
    idea = "IoT crop disease detection using Raspberry Pi and CNN for leaf monitoring"
    matches = [{
        "bm25_rank": 1,
        "vector_rank": 1,
        "shared_elements": ["crop", "disease", "raspberry", "monitoring"],
    }]

    routing = recommend_online_search(idea, matches)

    assert routing == {
        "search_online": False,
        "reason": "strong_local_match",
        "local_confidence": "strong",
    }


def test_novel_or_uncertain_specific_query_recommends_online_search() -> None:
    idea = "Edge federated anomaly detection for battery degradation in underwater robots"

    routing = recommend_online_search(idea, [])

    assert routing == {
        "search_online": True,
        "reason": "no_local_match",
        "local_confidence": "weak",
    }


def test_a_partial_local_match_does_not_suppress_online_recall() -> None:
    idea = "Edge federated anomaly detection for battery degradation in underwater robots"
    matches = [{
        "bm25_rank": 1,
        "vector_rank": 3,
        "shared_elements": ["battery"],
    }]

    routing = recommend_online_search(idea, matches)

    assert routing["search_online"] is True
    assert routing["reason"] == "local_match_uncertain"
