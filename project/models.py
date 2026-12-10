"""
    File: models.py
    Author: Khai Duc Pham (khaipduc@bu.edu), 12/9/2026
    Description: Data models for the Neighborhood Tool Library: Member, Tool,
    Loan, and Review, plus helper methods used by the views and templates.
"""
from datetime import date

from django.contrib.auth.models import User
from django.db import models
from django.db.models import Avg
from django.urls import reverse


class Member(models.Model):
    """A neighbor who can own tools and borrow tools from others."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    fname = models.CharField(max_length=100)
    lname = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    neighborhood = models.CharField(max_length=100)
    phone = models.CharField(max_length=20, blank=True)
    date_joined = models.DateField(default=date.today)
    profile_picture = models.URLField(max_length=500, blank=True)   # image URL
    profile_image_file = models.ImageField(upload_to="members/", blank=True)  # upload

    def __str__(self):
        return f"{self.fname} {self.lname}"

    def get_absolute_url(self):
        """Return the URL of this member's profile page."""
        return reverse("show_member", kwargs={"pk": self.pk})

    def get_image_url(self):
        """Return the URL if set, else the uploaded file's URL, else ''."""
        if self.profile_picture:
            return self.profile_picture
        if self.profile_image_file:
            return self.profile_image_file.url
        return ""

    def get_reviews_received(self):
        """Reviews written about tools this member owns, newest first."""
        return Review.objects.filter(loan__tool__owner=self).order_by("-date")

    def get_reviews_written(self):
        """Reviews this member wrote as a borrower, newest first."""
        return Review.objects.filter(loan__borrower=self).order_by("-date")

    def get_avg_rating_received(self):
        """Average rating across reviews of this member's tools, or None."""
        return self.get_reviews_received().aggregate(Avg("rating"))["rating__avg"]


class Tool(models.Model):
    """A tool listed by a Member (its owner) that others can borrow.

    Availability is not stored. It is computed from the dates of the
    tool's Approved loans (see is_free_for and current_loan).
    category: free-form text. condition: one of "New", "Good", "Fair".
    """
    owner = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="tools")
    name = models.CharField(max_length=100)
    description = models.TextField()
    category = models.CharField(max_length=100)
    condition = models.CharField(max_length=100)
    image = models.URLField(max_length=500, blank=True)              # image URL
    image_file = models.ImageField(upload_to="tools/", blank=True)   # upload

    def __str__(self):
        return f"{self.name} (owner: {self.owner})"

    def get_absolute_url(self):
        """Return the URL of this tool's detail page."""
        return reverse("show_tool", kwargs={"pk": self.pk})

    def get_image_url(self):
        """Return the URL if set, else the uploaded file's URL, else ''."""
        if self.image:
            return self.image
        if self.image_file:
            return self.image_file.url
        return ""

    def approved_loans(self):
        """Approved loans (reserved or out), soonest first."""
        return self.loans.filter(state="Approved").order_by("start_date")

    def pending_requests(self):
        """Requested loans waiting on the owner, oldest first."""
        return self.loans.filter(state="Requested").order_by("requested_at")

    def is_free_for(self, start, end):
        """True if no Approved loan overlaps start..end (inclusive)."""
        return not self.loans.filter(
            state="Approved", start_date__lte=end, due_date__gte=start
        ).exists()

    def current_loan(self):
        """The Approved loan that has the tool out right now (started and
        not returned, even if past due), or None."""
        return self.loans.filter(
            state="Approved", start_date__lte=date.today(),
            date_returned__isnull=True,
        ).first()

    def get_reviews(self):
        """All reviews of this tool, newest first."""
        return Review.objects.filter(loan__tool=self).order_by("-date")

    def get_avg_rating(self):
        """Average rating of this tool, or None if unreviewed."""
        return self.get_reviews().aggregate(Avg("rating"))["rating__avg"]

    def can_delete(self):
        """A tool may be deleted only if it has no loan history."""
        return not self.loans.exists()


class Loan(models.Model):
    """A borrower's reservation of a Tool for a specific date range.

    state is one of "Requested", "Approved", "Declined", "Returned".
    "Out now" and "overdue" are computed from dates, not stored.
    The return action must set state and date_returned together.
    """
    tool = models.ForeignKey(Tool, on_delete=models.CASCADE, related_name="loans")
    borrower = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="borrowed_tools")
    start_date = models.DateField()
    due_date = models.DateField()
    date_returned = models.DateField(null=True, blank=True)
    state = models.CharField(max_length=100)
    requested_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.borrower} - {self.tool.name} - {self.start_date} to {self.due_date}, {self.state}"

    def conflicts(self):
        """Approved loans of the same tool overlapping this loan's dates
        (excluding itself). Re-checked before approving."""
        return self.tool.loans.filter(
            state="Approved", start_date__lte=self.due_date, due_date__gte=self.start_date
        ).exclude(pk=self.pk)

    def is_overdue(self):
        """Approved, past due date, and not returned."""
        return (self.state == "Approved" and self.date_returned is None
                and self.due_date < date.today())

    def has_review(self):
        """True if a review already exists for this loan."""
        return self.reviews.exists()


class Review(models.Model):
    """A rating (1-5) and comment a borrower leaves about a Returned Loan.
    The 1-5 range and one-review-per-loan rule are enforced in the view."""
    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name="reviews")
    rating = models.IntegerField()
    comment = models.TextField()
    date = models.DateField(default=date.today)

    def __str__(self):
        return f"{self.loan.borrower} on {self.loan.tool.name}: {self.rating}/5"