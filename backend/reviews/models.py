from django.db import models


class Review(models.Model):
    review_id = models.CharField(max_length=40, unique=True)
    date = models.DateField()
    city = models.CharField(max_length=100)
    platform = models.CharField(max_length=40)
    rating = models.PositiveSmallIntegerField()
    review_text = models.TextField()

    class Meta:
        ordering = ["date", "review_id"]

    def __str__(self):
        return f"{self.review_id} — {self.rating}/5"


class ReviewLabel(models.Model):
    class Sentiment(models.TextChoices):
        POSITIVE = "positive", "Positive"
        NEUTRAL = "neutral", "Neutral"
        NEGATIVE = "negative", "Negative"

    review = models.ForeignKey(
        Review,
        on_delete=models.CASCADE,
        related_name="labels",
    )
    theme = models.CharField(max_length=120, db_index=True)
    sub_theme = models.CharField(max_length=120)
    sentiment = models.CharField(max_length=10, choices=Sentiment.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["review", "theme", "sub_theme"],
                name="unique_review_theme_subtheme",
            )
        ]
        ordering = ["review_id", "theme", "sub_theme"]

    def __str__(self):
        return f"{self.review.review_id} — {self.theme}/{self.sub_theme}"