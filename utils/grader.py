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

    prompt = f"""You are a strict, fair academic grader. Grade the student's answer against the questions and model answers.
Break the grade into clear rubric criteria totaling 10 points (e.g., Conceptual Accuracy: 5, Completeness: 3, Clarity/Terminology: 2).
Award points strictly based on what is written in the student's answer. Do not invent credit for missing concepts.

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