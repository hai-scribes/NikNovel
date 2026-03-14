"""Tests for Feature 7: Quality Evaluator."""
from __future__ import annotations

from niknovel.graph.store import WorldGraph


def _build_graph() -> WorldGraph:
    g = WorldGraph()
    g.add_node("arya", node_type="CHARACTER", name="Arya Stark")
    g.add_node("jon", node_type="CHARACTER", name="Jon Snow")
    g.add_node("winterfell", node_type="LOCATION", name="Winterfell")
    g.add_node("wall", node_type="LOCATION", name="The Wall")
    g.add_node("secret_poison", node_type="SECRET", content="Cersei poisoned the king")
    g.add_edge("jon", "wall", edge_type="LOCATED_AT")
    # arya does NOT have KNOWS edge to secret_poison
    return g


PROSE_WITH_DIALOGUE = '''
"I won't let you win," Arya said, her voice steady. The throne room gleamed with
golden light. She could hear the distant clang of metal. "You think you can stop me?"
Cersei replied with a cold smile. The scent of roses drifted from the gardens below.
Arya felt the cold stone beneath her feet.
''' + " word" * 300


PROSE_NO_DIALOGUE = '''
The throne room was vast and empty. Golden light filtered through stained glass windows,
casting colored patterns on the stone floor. Arya walked forward, her footsteps echoing.
The air smelled of dust and old stone.
''' + " word" * 200


PROSE_VISUAL_ONLY = '''
The red banners hung from the walls. Golden light poured through the windows. Cersei
wore a crimson gown that swept the floor. The Iron Throne gleamed darkly above them.
''' + " word" * 200


PROSE_SHORT = "Arya looked around. " * 7  # ~21 words, below 200 minimum


PROSE_WITH_LEAK = '''
Arya smiled, knowing that Cersei had poisoned the king with the secret_poison.
The knowledge of secret_poison gave her power.
''' + " word" * 200


PROSE_GOOD = '''
"Stand back," Arya warned, her blade catching the light. The throne room echoed
with the sound of boots on stone. She could smell the oil from the torches, feel
the cold draft from the open windows. "This ends now," she declared.
The queen's eyes narrowed. "You are brave, girl," Cersei said, her voice smooth
as silk. The distant thunder rolled across the sky.
''' + " word" * 200


# AC-1: Dialogue ratio check
def test_dialogue_ratio_check() -> None:
    from niknovel.engine.structural_checks import check_dialogue_ratio

    result = check_dialogue_ratio(PROSE_NO_DIALOGUE)
    assert result.dialogue_ratio < 0.15
    assert result.below_threshold is True


# AC-2: Sensory detail detection
def test_sensory_detail_check() -> None:
    from niknovel.engine.structural_checks import check_sensory_details

    result = check_sensory_details(PROSE_VISUAL_ONLY)
    assert "visual" in result.sensory_types
    assert len(result.missing_modalities) > 0


# AC-3: Word count within range
def test_word_count_check() -> None:
    from niknovel.engine.structural_checks import check_word_count

    result = check_word_count(PROSE_SHORT, min_words=200)
    assert result.word_count < 200
    assert result.below_minimum is True


# AC-4: Knowledge leak detection
def test_knowledge_leak_detection() -> None:
    from niknovel.engine.consistency_checks import check_knowledge_leaks

    graph = _build_graph()
    findings = check_knowledge_leaks(PROSE_WITH_LEAK, "arya", graph)
    assert len(findings) > 0
    assert any("secret_poison" in f.description for f in findings)


# AC-5: Character location consistency
def test_location_consistency() -> None:
    from niknovel.engine.consistency_checks import check_location_consistency

    prose_wrong_location = "Jon walked through the halls of Winterfell, admiring the ancient stones."
    graph = _build_graph()
    findings = check_location_consistency(prose_wrong_location, graph)
    assert len(findings) > 0
    assert any("jon" in f.description.lower() or "Jon" in f.description for f in findings)


# AC-6: Combined quality report
def test_combined_quality_report() -> None:
    from niknovel.engine.evaluator import QualityEvaluator

    graph = _build_graph()
    evaluator = QualityEvaluator(graph)

    report = evaluator.evaluate(PROSE_WITH_LEAK, pov_character_id="arya")
    assert len(report.structural_findings) + len(report.consistency_findings) > 0
    # Should have at least one finding with severity
    all_findings = report.structural_findings + report.consistency_findings
    assert all(f.severity in ("info", "warning", "error") for f in all_findings)


# AC-7: Pass threshold for acceptable prose
def test_quality_pass() -> None:
    from niknovel.engine.evaluator import QualityEvaluator

    graph = _build_graph()
    evaluator = QualityEvaluator(graph)

    report = evaluator.evaluate(PROSE_GOOD, pov_character_id="arya")
    error_findings = [f for f in report.structural_findings + report.consistency_findings if f.severity == "error"]
    assert report.passed is True
    assert len(error_findings) == 0
