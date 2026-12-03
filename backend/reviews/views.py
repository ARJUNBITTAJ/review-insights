import csv
import io
import json
import re
from datetime import date

from django.conf import settings
from django.db import connection, transaction
from django.http import HttpResponse
from rest_framework.decorators import api_view
from rest_framework.response import Response
from google import genai

from .models import Review, ReviewLabel


@api_view(["GET"])
def health(request):
    connection.ensure_connection()
    return Response({
        "status": "ok",
        "llm_configured": settings.LLM_CONFIGURED,
    })


def fallback_label(review):
    """Conservative no-key fallback; not a substitute for theme discovery."""
    text = review.review_text.strip()
    meaningful_text = re.sub(r"[\W_]+", "", text, flags=re.UNICODE)

    if len(meaningful_text) < 3 or text.lower() in {
        "ok", "okay", "asdf", "Ã°Å¸â€˜", "Ã°Å¸â€˜Å½"
    }:
        return "NONE", "NONE", "neutral"

    if review.rating >= 4:
        sentiment = "positive"
    elif review.rating <= 2:
        sentiment = "negative"
    else:
        sentiment = "neutral"

    return "Unclassified", "Unclassified", sentiment


@api_view(["POST"])
def import_reviews(request):
    uploaded_file = request.FILES.get("file")
    if not uploaded_file:
        return Response(
            {"error": "Upload a CSV in the 'file' field."},
            status=400,
        )

    try:
        content = uploaded_file.read().decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(content))
        required = {
            "review_id", "date", "city", "platform", "rating", "review_text"
        }

        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            return Response(
                {"error": "CSV must contain: " + ", ".join(sorted(required))},
                status=400,
            )

        rows = list(reader)
        if len(rows) > 1000:
            return Response(
                {"error": "CSV may contain at most 1,000 reviews."},
                status=400,
            )

        prepared = []
        for row in rows:
            review_id = (row.get("review_id") or "").strip()
            review_text = (row.get("review_text") or "").strip()

            if not review_id or not review_text:
                return Response(
                    {"error": "Each row needs a review_id and review_text."},
                    status=400,
                )

            rating = int(row["rating"])
            if not 1 <= rating <= 5:
                raise ValueError("Rating must be between 1 and 5.")

            prepared.append(Review(
                review_id=review_id,
                date=date.fromisoformat(row["date"].strip()),
                city=(row.get("city") or "").strip(),
                platform=(row.get("platform") or "").strip(),
                rating=rating,
                review_text=review_text,
            ))

    except (UnicodeDecodeError, csv.Error, ValueError, TypeError) as exc:
        return Response({"error": f"Invalid CSV: {exc}"}, status=400)

    with transaction.atomic():
        if Review.objects.exists():
            return Response(
                {"error": "Import is only allowed when the database is empty."},
                status=409,
            )

        Review.objects.bulk_create(prepared, batch_size=250)

        labels = []
        for review in Review.objects.all().iterator():
            theme, sub_theme, sentiment = fallback_label(review)
            labels.append(ReviewLabel(
                review=review,
                theme=theme,
                sub_theme=sub_theme,
                sentiment=sentiment,
            ))

        ReviewLabel.objects.bulk_create(labels, batch_size=250)

    return Response({
        "imported": len(prepared),
        "labels_created": len(labels),
        "labeling_mode": "fallback_no_llm",
    }, status=201)


@api_view(["GET"])
def export_labels(request):
    if not Review.objects.exists() or not ReviewLabel.objects.exists():
        return Response({"status": "labels_pending"}, status=202)

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="labels.csv"'

    writer = csv.writer(response)
    writer.writerow(["review_id", "theme", "sub_theme", "sentiment"])

    for label in ReviewLabel.objects.select_related("review").order_by(
        "review__review_id", "theme", "sub_theme"
    ).iterator():
        writer.writerow([
            label.review.review_id,
            label.theme,
            label.sub_theme,
            label.sentiment,
        ])

    return response


@api_view(["POST"])
def label_reviews(request):
    if not settings.LLM_CONFIGURED:
        return Response(
            {"error": "Gemini API key is not configured."},
            status=503,
        )

    reviews = list(Review.objects.all().order_by("review_id"))
    if not reviews:
        return Response(
            {"error": "Import reviews before labeling."},
            status=400,
        )

    client = genai.Client()
    generated_labels = []
    valid_sentiments = {"positive", "neutral", "negative"}

    try:
        for start in range(0, len(reviews), 10):
            batch = reviews[start:start + 10]
            payload = [
                {
                    "review_id": review.review_id,
                    "rating": review.rating,
                    "review_text": review.review_text,
                }
                for review in batch
            ]

            prompt = f"""
Label each customer review with one or more specific, concise themes and
sub-themes discovered from the review text. Do not use a fixed theme list.
Use sentiment based on the review text, not just the rating.
If the review has no meaningful customer feedback, return exactly one label
with theme="NONE", sub_theme="NONE", sentiment="neutral".
Otherwise, do not use NONE or Unclassified.

Return only a JSON array. Each item must have exactly these fields:
review_id, theme, sub_theme, sentiment.
sentiment must be positive, neutral, or negative.
Every input review_id must appear at least once.

Reviews:
{json.dumps(payload, ensure_ascii=False)}
"""

            response = client.models.generate_content(
                model=settings.LLM_MODEL,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            batch_labels = json.loads(response.text)

            if not isinstance(batch_labels, list):
                raise ValueError("Gemini response was not a JSON array.")

            expected_ids = {review.review_id for review in batch}
            seen_ids = set()

            for item in batch_labels:
                if not isinstance(item, dict):
                    raise ValueError("Gemini returned an invalid label item.")

                review_id = item.get("review_id")
                theme = str(item.get("theme", "")).strip()
                sub_theme = str(item.get("sub_theme", "")).strip()
                sentiment = str(item.get("sentiment", "")).strip().lower()

                if (
                    review_id not in expected_ids
                    or not theme
                    or not sub_theme
                    or len(theme) > 120
                    or len(sub_theme) > 120
                    or sentiment not in valid_sentiments
                ):
                    raise ValueError(
                        "Gemini returned a label with invalid fields."
                    )

                seen_ids.add(review_id)
                generated_labels.append({
                    "review_id": review_id,
                    "theme": theme,
                    "sub_theme": sub_theme,
                    "sentiment": sentiment,
                })

            if seen_ids != expected_ids:
                raise ValueError("Gemini did not label every review in a batch.")

    except Exception as exc:
        print(f"Gemini labeling exception: {type(exc).__name__}: {exc}")
        return Response(
            {
                "error": (
                    "Gemini labeling failed. Existing labels were left unchanged."
                )
            },
            status=502,
        )

    reviews_by_id = {review.review_id: review for review in reviews}
    labels_to_create = [
        ReviewLabel(
            review=reviews_by_id[item["review_id"]],
            theme=item["theme"],
            sub_theme=item["sub_theme"],
            sentiment=item["sentiment"],
        )
        for item in generated_labels
    ]

    with transaction.atomic():
        ReviewLabel.objects.all().delete()
        ReviewLabel.objects.bulk_create(labels_to_create, batch_size=250)

    return Response({
        "reviews_labeled": len(reviews),
        "labels_created": len(labels_to_create),
        "labeling_mode": "gemini",
    })