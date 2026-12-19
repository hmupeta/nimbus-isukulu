
package com.schoolerp.academics;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.UUID;
import org.springframework.stereotype.Service;

/**
 * Rolls per-assignment scores up into the term score shown on subject_results,
 * weighted by assignment.weight_pct. A teacher can still override the
 * computed score by hand before submitting — this just proposes a number.
 */
@Service
public class GradebookService {

    private final AssignmentScoreRepository scoreRepository;

    public GradebookService(AssignmentScoreRepository scoreRepository) {
        this.scoreRepository = scoreRepository;
    }

    public BigDecimal computeTermScore(UUID studentId, UUID subjectId, UUID classId, UUID termId) {
        List<WeightedScore> scores = scoreRepository.findWeightedScores(studentId, subjectId, classId, termId);

        BigDecimal totalWeight = scores.stream().map(WeightedScore::weightPct)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        if (totalWeight.compareTo(BigDecimal.ZERO) == 0) return BigDecimal.ZERO;

        BigDecimal weightedSum = scores.stream()
                .map(s -> s.percentageScored().multiply(s.weightPct()))
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        return weightedSum.divide(totalWeight, 2, RoundingMode.HALF_UP);
    }

    public record WeightedScore(BigDecimal percentageScored, BigDecimal weightPct) {}
}
