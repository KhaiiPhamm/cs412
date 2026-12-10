from django.contrib import admin
from .models import Member, Tool, Loan, Review
# Register your models here.
admin.site.register(Member)
admin.site.register(Tool)
admin.site.register(Loan)
admin.site.register(Review)