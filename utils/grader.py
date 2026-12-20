import os
from typing import List
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

class RubricItem(BaseModel):
    criterion: str = Field(description="Aspect being graded, e.g., Conceptual Accuracy, Completeness, Clarity")
    max_points: int = Field(ge=1, le=10)
    awarded_points: int = Field(ge=0, le=10)
    comment: str = Field(description="Brief justification for the points awarded")

class GradingResult(BaseModel):
    rubric_breakdown: List[RubricItem]
    feedback: str = Field(description="Concise overall feedback for the student")
    strengths: List[str]
    improvements: List[str]

def grade_submission(questions: str, model_answers: str, student_answer: str, model_name: str = "gemini-2.5-flash") -> dict:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set in environment variables.")

    genai_client = genai.Client(api_key=api_key)

    prompt = f"""You are a fair, experienced university computer science professor grading a short-answer exam.
Grade the student's answer against the questions and model answers, breaking the grade into clear rubric criteria totaling 10 points (e.g., Core Concept: 5, Key Details/Completeness: 3, Clarity: 2).

Calibration Rules:
1. Grade on conceptual equivalence, not literal wording. If the student gives a technically valid CS answer or a correct alternative approach that differs from the model answer's phrasing, award full or near-full credit (8-10/10).
2. Award generous partial credit for partial understanding. If the student shows relevant domain knowledge, gets part of the concept right, or answers from a slightly different angle, score in the 4-7/10 range rather than 0.
3. Reserve 0-2/10 strictly for blank, nonsensical, completely off-topic, or fundamentally wrong answers.
4. Keep scoring proportional:
   - 9-10: Conceptually accurate and complete (even if concise or paraphrased).
   - 7-8: Mostly correct with a minor omission or slight imprecision.
   - 4-6: Partially correct, incomplete, or shows relevant intuition with gaps.
   - 1-3: Mostly incorrect with only a faint trace of the right idea.
   - 0: Blank, irrelevant, or completely wrong.

Questions:
{questions}

Model Answers:
{model_answers}

Student Answer:
{student_answer}
"""

    response = genai_client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=GradingResult,
            temperature=0.0,  # Deterministic grading
        ),
    )

    parsed: GradingResult = response.parsed

    # Deterministic score reconciliation in Python (clamped per item)
    total_awarded = 0
    total_max = 0
    for item in parsed.rubric_breakdown:
        clamped = max(0, min(item.awarded_points, item.max_points))
        item.awarded_points = clamped
        total_awarded += clamped
        total_max += item.max_points

    # Human-readable string so existing HTML templates render cleanly without breaking
    breakdown_lines = [
        f"- {item.criterion}: {item.awarded_points}/{item.max_points} ({item.comment})"
        for item in parsed.rubric_breakdown
    ]
    formatted_grade = (
        f"Score: {total_awarded}/{total_max}\n\n"
        f"Feedback: {parsed.feedback}\n\n"
        f"Rubric Breakdown:\n" + "\n".join(breakdown_lines)
    )

    return {
        "score": total_awarded,
        "max_score": total_max,
        "formatted_grade": formatted_grade,
        "details": parsed.model_dump(),
    }