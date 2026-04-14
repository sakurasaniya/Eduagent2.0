from models.schemas import RunArtifact, AttemptRecord, FinalRecord


class AgentPipeline:
    def __init__(self, generator, reviewer, refiner, tagger):
        self.generator = generator
        self.reviewer = reviewer
        self.refiner = refiner
        self.tagger = tagger
        self.max_refinements = 2

    def run(self, input_data):

        artifact = RunArtifact.start(input_data)

        try:
            current = self.generator.generate(input_data)
        except Exception as e:
            artifact.final = FinalRecord(
                status="rejected",
                reason=f"Generator failed: {str(e)}"
            )
            artifact.finish()
            return artifact

        for i in range(1, self.max_refinements + 2):

            attempt = AttemptRecord(
                attempt=i,
                draft=current
            )

            try:
                review = self.reviewer.review(input_data, current)
                attempt.review = review
            except Exception as e:
                attempt.review_error = str(e)
                artifact.attempts.append(attempt)
                artifact.final = FinalRecord(
                    status="rejected",
                    reason="Reviewer failed"
                )
                artifact.finish()
                return artifact

            if review.passed:
                # ✅ FIXED: pass both required arguments
                tags = self.tagger.tag(
                    generator_input=input_data,
                    content=current
                )

                artifact.attempts.append(attempt)
                artifact.final = FinalRecord(
                    status="approved",
                    content=current,
                    tags=tags
                )
                artifact.finish()
                return artifact

            if i <= self.max_refinements:
                current = self.refiner.refine(current, review.feedback)

            artifact.attempts.append(attempt)

        artifact.final = FinalRecord(
            status="rejected",
            reason="Max refinement attempts exceeded"
        )
        artifact.finish()
        return artifact