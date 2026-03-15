"""Quality evaluator combining structural and consistency checks."""
from __future__ import annotations

from dataclasses import dataclass, field

from niknovel.engine.consistency_checks import Finding, check_knowledge_leaks, check_location_consistency
from niknovel.engine.structural_checks import check_dialogue_ratio, check_pacing_variety, check_sensory_details, check_word_count, classify_scene_type
from niknovel.graph.store import WorldGraph


@dataclass
class QualityReport:
    """Combined quality report."""
    passed: bool
    structural_findings: list[Finding] = field(default_factory=list)
    consistency_findings: list[Finding] = field(default_factory=list)
    overall_score: float = 1.0


class QualityEvaluator:
    """Evaluates prose quality with structural and consistency checks."""

    def __init__(self, graph: WorldGraph) -> None:
        self.graph = graph

    def evaluate(
        self,
        prose: str,
        pov_character_id: str = "",
        recent_scene_types: list[str] | None = None,
    ) -> QualityReport:
        """Run all quality checks and return a report."""
        structural: list[Finding] = []
        consistency: list[Finding] = []

        # Structural checks
        dialogue = check_dialogue_ratio(prose)
        if dialogue.below_threshold:
            structural.append(Finding(
                description=f"Dialogue ratio {dialogue.dialogue_ratio} is below minimum 0.15",
                severity="warning",
                category="dialogue_ratio",
            ))

        sensory = check_sensory_details(prose)
        if sensory.missing_modalities:
            structural.append(Finding(
                description=f"Missing sensory modalities: {', '.join(sensory.missing_modalities)}",
                severity="info",
                category="sensory_detail",
            ))

        word_count = check_word_count(prose)
        if word_count.below_minimum:
            structural.append(Finding(
                description=f"Word count {word_count.word_count} is below minimum 200",
                severity="warning",
                category="word_count",
            ))
        # Pacing variety check
        if recent_scene_types is not None:
            current_type = classify_scene_type(prose)
            pacing = check_pacing_variety(current_type, recent_scene_types)
            if pacing.repetitive:
                structural.append(Finding(
                    description=pacing.suggestion,
                    severity="warning",
                    category="pacing_variety",
                ))

        if word_count.above_maximum:
            structural.append(Finding(
                description=f"Word count {word_count.word_count} exceeds maximum 800",
                severity="warning",
                category="word_count",
            ))

        # Consistency checks (require POV character)
        if pov_character_id:
            knowledge_leaks = check_knowledge_leaks(prose, pov_character_id, self.graph)
            consistency.extend(knowledge_leaks)

            location_issues = check_location_consistency(prose, self.graph)
            consistency.extend(location_issues)

        # Determine pass/fail
        all_findings = structural + consistency
        has_errors = any(f.severity == "error" for f in all_findings)

        # Score: start at 1.0, deduct for findings
        score = 1.0
        for f in all_findings:
            if f.severity == "error":
                score -= 0.2
            elif f.severity == "warning":
                score -= 0.1
            elif f.severity == "info":
                score -= 0.02
        score = max(0.0, min(1.0, score))

        return QualityReport(
            passed=not has_errors,
            structural_findings=structural,
            consistency_findings=consistency,
            overall_score=round(score, 2),
        )
