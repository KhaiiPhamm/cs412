"""
    File: forms.py
    Author: Khai Duc Pham (khaipduc@bu.edu), 12/9/2026
    Description: Defines the forms used by the Tool Library to create and
    update members, tools, loan requests, and reviews. Each form only lists
    its model and fields; the views add the rest (owner, borrower, state...).
"""
from django import forms
from .models import *


class MemberForm(forms.ModelForm):
    """A form to create or update a Member in the database.
    The linked User is not part of this form: CreateMemberView builds it
    separately with Django's UserCreationForm."""

    class Meta:
        '''associate this form with a model from our database.'''
        model = Member
        fields = ['fname', 'lname', 'email', 'neighborhood', 'phone',
                  'profile_picture', 'profile_image_file']


class ToolForm(forms.ModelForm):
    """A form to create or update a Tool. The owner is set by the view, and
    the category and condition inputs are written by hand in the template."""

    class Meta:
        '''associate this form with a model from our database.'''
        model = Tool
        fields = ['name', 'description', 'category', 'condition', 'image', 'image_file']


class LoanForm(forms.ModelForm):
    """A form to request a loan: the borrower only chooses the dates. The
    tool, borrower, and state are set by RequestLoanView."""

    class Meta:
        '''associate this form with a model from our database.'''
        model = Loan
        fields = ['start_date', 'due_date']


class ReviewForm(forms.ModelForm):
    """A form to review a returned loan. The loan is set by CreateReviewView."""

    class Meta:
        '''associate this form with a model from our database.'''
        model = Review
        fields = ['rating', 'comment']