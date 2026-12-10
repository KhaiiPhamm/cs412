"""
    File: urls.py
    Author: Khai Duc Pham (khaipduc@bu.edu), 12/9/2026
    Description: URL patterns for the Tool Library: tools, members, reviews,
    the loan workflow, authentication, and the three report pages
    (reports/popular, reports/overdue, reports/members).
"""
from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # tools: read, then create / update / delete, then borrow
    path('', views.ToolListView.as_view(), name='show_all_tools'),
    path('tool/<int:pk>', views.ToolDetailView.as_view(), name='show_tool'),
    path('tool/create', views.CreateToolView.as_view(), name='create_tool'),
    path('tool/<int:pk>/update', views.UpdateToolView.as_view(), name='update_tool'),
    path('tool/<int:pk>/delete', views.DeleteToolView.as_view(), name='delete_tool'),
    path('tool/<int:pk>/borrow', views.RequestLoanView.as_view(), name='request_loan'),

    # members
    path('members', views.MemberListView.as_view(), name='show_all_members'),
    path('member/<int:pk>', views.MemberDetailView.as_view(), name='show_member'),
    path('profile', views.ShowMyProfileView.as_view(), name='show_my_profile'),
    path('profile/update', views.UpdateMemberView.as_view(), name='update_member'),

    # reviews
    path('reviews', views.ReviewListView.as_view(), name='show_all_reviews'),
    path('loan/<int:pk>/review', views.CreateReviewView.as_view(), name='create_review'),

    # loan workflow: owner actions (approve, decline, return), borrower
    # action (cancel), and the two personal pages that list loans
    path('loan/<int:pk>/approve', views.ApproveLoanView.as_view(), name='approve_loan'),
    path('loan/<int:pk>/decline', views.DeclineLoanView.as_view(), name='decline_loan'),
    path('loan/<int:pk>/return', views.ReturnLoanView.as_view(), name='return_loan'),
    path('loan/<int:pk>/cancel', views.CancelLoanView.as_view(), name='cancel_loan'),
    path('my_loans', views.MyLoansView.as_view(), name='my_loans'),
    path('requests', views.IncomingRequestsView.as_view(), name='incoming_requests'),

    # reports: function-based views (see the end of views.py)
    path('reports/popular', views.popular_tools_report, name='popular_tools_report'),
    path('reports/overdue', views.overdue_report, name='overdue_report'),
    path('reports/members', views.member_summary_report, name='member_summary_report'),

    # authentication: built-in login/logout views plus our own confirmation
    # page and registration view
    path('login', auth_views.LoginView.as_view(template_name='project/login.html'), name='login'),
    path('logout', auth_views.LogoutView.as_view(next_page='logout_confirmation'), name='logout'),
    path('logout_confirmation', views.LogoutView.as_view(), name='logout_confirmation'),
    path('register', views.CreateMemberView.as_view(), name='create_member'),
]