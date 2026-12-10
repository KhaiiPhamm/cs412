"""
    File: views.py
    Author: Khai Duc Pham (khaipduc@bu.edu), 12/9/2026
    Description: View classes for the Tool Library's read-only pages (tools,
    members, reviews), the login/logout confirmation pages, and member
    registration, plus the write views: tool create/update/delete, member
    update, the loan workflow (request, approve, decline, return, cancel),
    the My Loans / Requests pages, and reviews, plus the search and filter
    options on the tool list and the review list. The three function-based
    report views (most-borrowed tools, overdue loans, member summary).
"""
from datetime import date
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Avg, Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView, TemplateView
from .forms import MemberForm, ToolForm, LoanForm, ReviewForm
from .models import Member, Tool, Loan, Review

# the only condition values a tool may have (the template builds its
# dropdown from this list, and ToolFormMixin checks the submitted value)
CONDITIONS = ['New', 'Good', 'Fair']


class MemberRequiredMixin(LoginRequiredMixin):
    """Require login, and give views the logged-in user's Member"""

    def get_login_url(self) -> str:
        '''return the URL required for login'''
        return reverse('login')

    def get_logged_in_member(self):
        '''Return the Member linked to the logged-in User, or None if the
        User has no Member'''
        return Member.objects.filter(user=self.request.user).first()

    def get_context_data(self, **kwargs):
        '''Add the logged-in Member to the template context as "me".'''
        context = super().get_context_data(**kwargs)
        context['me'] = self.get_logged_in_member()
        return context


class ToolListView(ListView):
    '''Home page: show tools as cards. The form at the top of the page can
    narrow them down by search text, category, condition, neighborhood, and
    "free for these dates". Every filter is a GET value in the URL, so a
    filtered page can be bookmarked, and a blank filter is simply skipped.'''

    model = Tool
    template_name = "project/tool_list.html"
    context_object_name = 'tools'

    # set by get_queryset when the dates are unusable; the template shows it
    date_error = None

    def get_queryset(self):
        '''Start with every tool, then narrow the list one filter at a time.'''
        # select_related("owner") fetches each tool's owner in the same
        # query, since every card shows the owner
        tools = Tool.objects.select_related('owner').order_by('name')

        # read the form values; .strip() so a stray space is not a search
        q = self.request.GET.get('q', '').strip()
        category = self.request.GET.get('category', '')
        condition = self.request.GET.get('condition', '')
        neighborhood = self.request.GET.get('neighborhood', '')
        start = self.request.GET.get('start', '')
        end = self.request.GET.get('end', '')

        if q:
            # like mini_insta's SearchView: one query per field, combined
            # with | so a tool matches if the text is in either field
            from_name = tools.filter(name__icontains=q)
            from_description = tools.filter(description__icontains=q)
            tools = from_name | from_description

        if category:
            tools = tools.filter(category=category)

        if condition:
            tools = tools.filter(condition=condition)

        if neighborhood:
            # the neighborhood belongs to the owner, so follow the foreign key
            tools = tools.filter(owner__neighborhood=neighborhood)

        # "free for these dates" needs both dates, and they must make sense
        self.date_error = None
        if start or end:
            if not (start and end):
                self.date_error = 'Enter both a start date and an end date.'
            else:
                try:
                    start_date = date.fromisoformat(start)
                    end_date = date.fromisoformat(end)
                except ValueError:
                    self.date_error = 'Dates must look like YYYY-MM-DD.'
                else:
                    if end_date < start_date:
                        self.date_error = 'The end date cannot be before the start date.'
                    else:
                        # is_free_for compares the dates with the tool's
                        # Approved loans (a Python method, not a database
                        # filter), so keep the tools it says are free.
                        # This turns the result into a plain list, which
                        # ListView and the template handle the same way.
                        tools = [tool for tool in tools
                                 if tool.is_free_for(start_date, end_date)]

        return tools

    def get_context_data(self, **kwargs):
        '''Add the dropdown choices, the current filter values (so the form
        keeps what was typed), and the date error if there is one.'''
        context = super().get_context_data(**kwargs)

        # distinct() gives each value once, so the dropdowns have no repeats
        context['categories'] = Tool.objects.values_list(
            'category', flat=True).distinct().order_by('category')
        context['neighborhoods'] = Tool.objects.values_list(
            'owner__neighborhood', flat=True).distinct().order_by('owner__neighborhood')
        context['conditions'] = CONDITIONS

        # echo the submitted values back to the form
        context['q'] = self.request.GET.get('q', '').strip()
        context['category'] = self.request.GET.get('category', '')
        context['condition'] = self.request.GET.get('condition', '')
        context['neighborhood'] = self.request.GET.get('neighborhood', '')
        context['start'] = self.request.GET.get('start', '')
        context['end'] = self.request.GET.get('end', '')
        context['date_error'] = self.date_error

        # lets the page say "no tools match" instead of "none listed yet"
        context['filtering'] = bool(
            context['q'] or context['category'] or context['condition']
            or context['neighborhood'] or context['start'] or context['end'])
        return context


class ToolDetailView(DetailView):
    '''Show the details for one tool.'''

    model = Tool
    template_name = "project/tool_detail.html"
    context_object_name = 'tool'

    def get_context_data(self, **kwargs):
        '''Add "me" (the logged-in Member or None) and "is_owner" so the
        template can decide which buttons to show.'''
        context = super().get_context_data(**kwargs)

        # this page is public, so there is no login mixin: look up the
        # Member by hand, the same way mini_insta's PostDetailView does
        me = None
        if self.request.user.is_authenticated:
            me = Member.objects.filter(user=self.request.user).first()
        context['me'] = me
        context['is_owner'] = bool(me) and me == self.object.owner
        return context


class MemberListView(ListView):
    '''Show every member with how many tools they own.'''

    model = Member
    template_name = "project/member_list.html"
    context_object_name = 'members'

    def get_queryset(self):
        '''annotate() adds a num_tools attribute to each member, counted by
        the database (the related_name on Tool.owner is "tools").'''
        return Member.objects.annotate(num_tools=Count('tools')).order_by('lname', 'fname')


class MemberDetailView(DetailView):
    '''Show the details for one member. The template calls the Member
    get_* methods for their tools' ratings and reviews.'''

    model = Member
    template_name = "project/member_detail.html"
    context_object_name = 'member'


class ShowMyProfileView(MemberRequiredMixin, DetailView):
    '''Show the logged-in member's own profile (reuses the member page).'''

    template_name = "project/member_detail.html"
    context_object_name = 'member'

    def get_object(self):
        '''Return the logged-in Member instead of looking one up by pk. If
        the user has no Member this returns None and the template shows a
        prompt instead of crashing.'''
        return self.get_logged_in_member()


class ReviewListView(ListView):
    '''Show every review, newest first. The form at the top can narrow the
    list by tool name and by a minimum rating (both are GET values).'''

    model = Review
    template_name = "project/review_list.html"
    context_object_name = 'reviews'

    def get_min_rating(self):
        '''Return the minimum rating from the URL as a number from 1 to 5,
        or None if it is blank or not usable (so a bad value is ignored
        instead of crashing the page).'''
        try:
            number = int(self.request.GET.get('min_rating', ''))
        except ValueError:
            return None
        if number < 1 or number > 5:
            return None
        return number

    def get_queryset(self):
        '''Newest reviews first, narrowed by the tool name and minimum
        rating if they were given. select_related follows the review's loan
        to its tool and borrower in one query, since each row shows both.'''
        reviews = Review.objects.select_related(
            'loan__tool', 'loan__borrower').order_by('-date', '-pk')

        # a review belongs to a loan, and the loan to a tool, so the tool's
        # name is reached through two foreign keys
        tool_name = self.request.GET.get('tool', '').strip()
        if tool_name:
            reviews = reviews.filter(loan__tool__name__icontains=tool_name)

        min_rating = self.get_min_rating()
        if min_rating:
            # gte = "greater than or equal to"
            reviews = reviews.filter(rating__gte=min_rating)

        return reviews

    def get_context_data(self, **kwargs):
        '''Add the current filter values so the form keeps what was chosen,
        and the 1-5 choices for the rating dropdown.'''
        context = super().get_context_data(**kwargs)
        context['tool_name'] = self.request.GET.get('tool', '').strip()
        context['min_rating'] = self.get_min_rating()
        context['rating_choices'] = [1, 2, 3, 4, 5]
        context['filtering'] = bool(context['tool_name'] or context['min_rating'])
        return context


class LogoutView(TemplateView):
    """Show the logged-out page (the built-in LogoutView redirects here)."""

    template_name = "project/logout_confirmation.html"


class CreateMemberView(CreateView):
    """Register: create a User (username/password) and its Member together."""

    form_class = MemberForm
    template_name = "project/create_member_form.html"

    def get_context_data(self, **kwargs):
        '''Add the User form to the context beside the Member form.'''
        context = super().get_context_data(**kwargs)

        if 'user_form' not in context:
            if self.request.method == 'POST':
                # redisplay what was typed (with its errors) if the Member
                # form was the one that failed
                context['user_form'] = UserCreationForm(self.request.POST)
            else:
                context['user_form'] = UserCreationForm()

        return context

    def form_valid(self, form):
        '''Called only when the Member form is valid; the User form still
        has to be checked here.'''
        user_form = UserCreationForm(self.request.POST)

        if not user_form.is_valid():
            # bad username/password: show the page again with both forms
            return self.render_to_response(
                self.get_context_data(form=form, user_form=user_form))

        # save() creates the User and returns it
        user = user_form.save()

        # log the new user in
        login(self.request, user, backend='django.contrib.auth.backends.ModelBackend')

        # attach the User to the Member before it is saved
        form.instance.user = user

        # delegate the rest (saving the Member) to the superclass
        return super().form_valid(form)

    def get_success_url(self) -> str:
        '''After registering, go to the home page.'''
        return reverse('show_all_tools')


class ToolFormMixin(MemberRequiredMixin):
    """Shared by CreateToolView and UpdateToolView: both pages need the
    category suggestions and condition list, and both clean up the form the
    same way before saving."""

    form_class = ToolForm

    def get_context_data(self, **kwargs):
        '''Add the datalist suggestions and the condition dropdown values.'''
        context = super().get_context_data(**kwargs)
        # distinct() gives each category once; the template turns them into
        # the <datalist> options for the category input
        context['categories'] = Tool.objects.values_list(
            'category', flat=True).distinct().order_by('category')
        context['conditions'] = CONDITIONS
        return context

    def form_valid(self, form):
        '''Normalize the category, check the condition, then save.'''
        # "power tool " and "POWER TOOL" both become "Power Tool", so the
        # category suggestions do not fill up with near-duplicates
        form.instance.category = form.cleaned_data['category'].strip().title()

        # the condition <select> is written by hand, so a forged request
        # could send any text: only accept the three allowed values
        if form.cleaned_data['condition'] not in CONDITIONS:
            form.add_error('condition', 'Choose New, Good, or Fair.')
            return self.form_invalid(form)

        # delegate the saving to the generic view
        return super().form_valid(form)


class CreateToolView(ToolFormMixin, CreateView):
    """Let a logged-in member list a new tool."""

    template_name = "project/tool_form.html"

    def form_valid(self, form):
        '''Set the owner (a foreign key) before the tool is saved.'''
        me = self.get_logged_in_member()

        # a login with no Member (like a superuser) cannot own a tool
        if me is None:
            form.add_error(None, 'You need a member profile before you can list a tool.')
            return self.form_invalid(form)

        form.instance.owner = me

        # ToolFormMixin.form_valid cleans the category, then saves
        return super().form_valid(form)


class UpdateToolView(ToolFormMixin, UpdateView):
    """Let an owner edit one of their own tools."""

    model = Tool
    template_name = "project/update_tool_form.html"

    def get_queryset(self):
        '''Only the logged-in member's own tools can be edited; any other
        pk gives a 404 (the same way mini_insta's UpdatePostView works).'''
        return Tool.objects.filter(owner=self.get_logged_in_member())


class DeleteToolView(MemberRequiredMixin, DeleteView):
    """Let an owner delete a tool, but only one with no loan history."""

    model = Tool
    template_name = "project/delete_tool_form.html"

    def get_queryset(self):
        '''Only the logged-in member's own tools can be deleted.'''
        return Tool.objects.filter(owner=self.get_logged_in_member())

    def form_valid(self, form):
        '''Delete the tool unless it has loans: deleting it would also
        erase those loans and their reviews (CASCADE).'''
        if not self.object.can_delete():
            return self.render_to_response(self.get_context_data(
                error='This tool has loan history, so it cannot be deleted.'))
        return super().form_valid(form)

    def get_success_url(self) -> str:
        '''After deleting, go back to the home page.'''
        return reverse('show_all_tools')


class UpdateMemberView(MemberRequiredMixin, UpdateView):
    """Let the logged-in member edit their own profile."""

    form_class = MemberForm
    template_name = "project/update_member_form.html"

    def get_object(self):
        '''Return the logged-in Member (no pk in the URL). A login with no
        Member gets a 404, because there is nothing to update.'''
        me = self.get_logged_in_member()
        if me is None:
            raise Http404("No member profile for this login.")
        return me


class RequestLoanView(MemberRequiredMixin, CreateView):
    """Let a member ask to borrow a tool for a range of dates."""

    form_class = LoanForm
    template_name = "project/loan_form.html"

    def get_tool(self):
        '''Return the tool whose pk is in the URL (404 if it does not exist).'''
        return get_object_or_404(Tool, pk=self.kwargs['pk'])

    def get_context_data(self, **kwargs):
        '''Add the tool so the page can show its name and reserved dates.'''
        context = super().get_context_data(**kwargs)
        context['tool'] = self.get_tool()
        return context

    def form_valid(self, form):
        '''Check every borrowing rule; only a fully valid request is saved.'''
        tool = self.get_tool()
        me = self.get_logged_in_member()
        start = form.cleaned_data['start_date']
        due = form.cleaned_data['due_date']

        # find the first rule that is broken (error stays None if none are)
        error = None
        if me is None:
            error = 'You need a member profile before you can borrow a tool.'
        elif me == tool.owner:
            error = 'You cannot borrow your own tool.'
        elif due < start:
            error = 'The due date cannot be before the start date.'
        elif start < date.today():
            error = 'The start date cannot be in the past.'
        elif not tool.is_free_for(start, due):
            # only Approved loans block dates (see Tool.is_free_for)
            error = 'The tool is already reserved for some of those dates.'
        elif Loan.objects.filter(tool=tool, borrower=me, state="Requested",
                                 start_date__lte=due, due_date__gte=start).exists():
            error = 'You already have a pending request for overlapping dates.'

        if error:
            # add_error(None, ...) is a form-wide error, shown above the form
            form.add_error(None, error)
            return self.form_invalid(form)

        # fill in the foreign keys and the starting state, then save
        form.instance.tool = tool
        form.instance.borrower = me
        form.instance.state = "Requested"
        return super().form_valid(form)

    def get_success_url(self) -> str:
        '''After requesting, show the borrower their loans.'''
        return reverse('my_loans')


class IncomingRequestsView(MemberRequiredMixin, TemplateView):
    """The owner's page: loans on tools they own, split by state. The owner
    action views below extend this class so that, when an action fails, they
    can show this same page again with an error message."""

    template_name = "project/incoming_requests.html"

    def get_context_data(self, **kwargs):
        '''Add the owner's loans, grouped by state.'''
        context = super().get_context_data(**kwargs)

        # every loan on a tool this member owns (select_related fetches the
        # tool and borrower up front, since each row shows both)
        loans = Loan.objects.filter(tool__owner=context['me']).select_related('tool', 'borrower')

        context['requested'] = loans.filter(state="Requested").order_by('requested_at')
        context['approved'] = loans.filter(state="Approved").order_by('start_date')
        context['history'] = loans.filter(state__in=["Declined", "Returned"]).order_by('-start_date')
        return context

    def get_owned_loan(self, pk):
        '''Return loan pk if it is on one of this member's tools; otherwise
        404, so an owner cannot touch someone else's loans.'''
        loan = Loan.objects.filter(pk=pk, tool__owner=self.get_logged_in_member()).first()
        if loan is None:
            raise Http404("No such loan.")
        return loan


class ApproveLoanView(IncomingRequestsView):
    """The owner approves a Requested loan, which reserves its dates."""

    def get(self, request, *args, **kwargs):
        '''Approve the loan, then go back to the Requests page.'''
        loan = self.get_owned_loan(kwargs['pk'])

        error = None
        if loan.state != "Requested":
            error = 'Only a requested loan can be approved.'
        elif loan.conflicts().exists():
            # another loan was approved for overlapping dates after this
            # request was made, so check again now
            error = 'Those dates now overlap an approved loan. Decline this request instead.'

        if error:
            return self.render_to_response(self.get_context_data(error=error))

        loan.state = "Approved"
        loan.save()
        return redirect('incoming_requests')

    def post(self, request, *args, **kwargs):
        '''The buttons submit a form (POST); do the same work as get.'''
        return self.get(request, *args, **kwargs)


class DeclineLoanView(IncomingRequestsView):
    """The owner declines a Requested loan (it stays in the history)."""

    def get(self, request, *args, **kwargs):
        '''Decline the loan, then go back to the Requests page.'''
        loan = self.get_owned_loan(kwargs['pk'])

        if loan.state != "Requested":
            return self.render_to_response(self.get_context_data(
                error='Only a requested loan can be declined.'))

        loan.state = "Declined"
        loan.save()
        return redirect('incoming_requests')

    def post(self, request, *args, **kwargs):
        '''The buttons submit a form (POST); do the same work as get.'''
        return self.get(request, *args, **kwargs)


class ReturnLoanView(IncomingRequestsView):
    """The owner marks an Approved loan as returned, which frees its dates."""

    def get(self, request, *args, **kwargs):
        '''Mark the loan returned, then go back to the Requests page.'''
        loan = self.get_owned_loan(kwargs['pk'])

        if loan.state != "Approved":
            return self.render_to_response(self.get_context_data(
                error='Only an approved loan can be marked returned.'))

        # state and date_returned must always change together
        loan.state = "Returned"
        loan.date_returned = date.today()
        loan.save()
        return redirect('incoming_requests')

    def post(self, request, *args, **kwargs):
        '''The buttons submit a form (POST); do the same work as get.'''
        return self.get(request, *args, **kwargs)


class MyLoansView(MemberRequiredMixin, TemplateView):
    """The borrower's page: loans they asked for, split by state. CancelLoanView
    extends this class so it can show the page again with an error."""

    template_name = "project/my_loans.html"

    def get_context_data(self, **kwargs):
        '''Add the member's borrowed loans, grouped by state.'''
        context = super().get_context_data(**kwargs)

        loans = Loan.objects.filter(borrower=context['me']).select_related('tool', 'tool__owner')

        context['requested'] = loans.filter(state="Requested").order_by('start_date')
        context['approved'] = loans.filter(state="Approved").order_by('start_date')
        context['returned'] = loans.filter(state="Returned").order_by('-start_date')
        context['declined'] = loans.filter(state="Declined").order_by('-start_date')
        return context


class CancelLoanView(MyLoansView):
    """The borrower cancels their own Requested loan (this deletes it)."""

    def get(self, request, *args, **kwargs):
        '''Delete the request, then go back to My Loans.'''
        # filtering by borrower means only your own loans can be found
        loan = Loan.objects.filter(pk=kwargs['pk'], borrower=self.get_logged_in_member()).first()
        if loan is None:
            raise Http404("No such loan.")

        if loan.state != "Requested":
            return self.render_to_response(self.get_context_data(
                error='Only a request that is still waiting can be cancelled.'))

        loan.delete()
        return redirect('my_loans')

    def post(self, request, *args, **kwargs):
        '''The buttons submit a form (POST); do the same work as get.'''
        return self.get(request, *args, **kwargs)


class CreateReviewView(MemberRequiredMixin, CreateView):
    """Let a borrower review a loan once it has been returned."""

    form_class = ReviewForm
    template_name = "project/review_form.html"

    def get_loan(self):
        '''Return the loan in the URL if the logged-in member borrowed it
        (404 otherwise), so nobody can review someone else's loan.'''
        loan = Loan.objects.filter(pk=self.kwargs['pk'], borrower=self.get_logged_in_member()).first()
        if loan is None:
            raise Http404("No such loan.")
        return loan

    def get_context_data(self, **kwargs):
        '''Add the loan, and "allowed" so the page can hide the form when
        a review is not possible (not returned yet, or already reviewed).'''
        context = super().get_context_data(**kwargs)
        loan = self.get_loan()
        context['loan'] = loan
        context['allowed'] = loan.state == "Returned" and not loan.has_review()
        return context

    def form_valid(self, form):
        '''Check the review rules, then attach the loan and save.'''
        loan = self.get_loan()
        rating = form.cleaned_data['rating']

        if loan.state != "Returned" or loan.has_review():
            form.add_error(None, 'This loan cannot be reviewed.')
            return self.form_invalid(form)
        if rating < 1 or rating > 5:
            form.add_error('rating', 'The rating must be between 1 and 5.')
            return self.form_invalid(form)

        form.instance.loan = loan
        return super().form_valid(form)

    def get_success_url(self) -> str:
        '''After reviewing, show the tool that was reviewed.'''
        return reverse('show_tool', kwargs={'pk': self.object.loan.tool.pk})


def popular_tools_report(request):
    '''Report 1: the most-borrowed tools, each with its average rating.'''

    template_name = "project/popular_tools_report.html"

    # filter() comes BEFORE annotate() on purpose: only Approved and Returned
    # loans really happened, so Requested and Declined loans are left out of
    # the count. Django reuses that same filtered join for the annotations,
    # so num_loans counts only those loans. (A tool that was never actually
    # borrowed is therefore not listed.)
    #   num_loans  = how many loans the tool had (distinct=True so the extra
    #                join to reviews cannot count a loan twice)
    #   avg_rating = average of the ratings on those loans' reviews, or None
    #                when the tool has no reviews yet
    # Most-borrowed first; ties are broken by name so the order is stable.
    tools = Tool.objects.filter(loans__state__in=["Approved", "Returned"]).annotate(
        num_loans=Count('loans', distinct=True),
        avg_rating=Avg('loans__reviews__rating'),
    ).select_related('owner').order_by('-num_loans', 'name')

    context = {'tools': tools}
    return render(request, template_name, context=context)


def overdue_report(request):
    '''Report 2: every loan that is past its due date and not yet returned,
    with how many days late it is.'''

    template_name = "project/overdue_report.html"
    today = date.today()

    # same rule as Loan.is_overdue(), written as a database filter: Approved,
    # not returned, and due before today. The oldest due date (the most
    # overdue) comes first. select_related fetches the tool, its owner, and
    # the borrower up front, since every row shows them.
    loans = Loan.objects.filter(
        state="Approved", date_returned__isnull=True, due_date__lt=today
    ).select_related('tool__owner', 'borrower').order_by('due_date')

    # days overdue is not stored anywhere, so work it out here: subtracting
    # two dates gives a timedelta, and .days is the whole number of days
    rows = []
    for loan in loans:
        days_overdue = (today - loan.due_date).days
        rows.append({'loan': loan, 'days_overdue': days_overdue})

    context = {'rows': rows, 'today': today}
    return render(request, template_name, context=context)


def member_summary_report(request):
    '''Report 3: one row per member with the tools they own, the tools they
    have borrowed, and the average rating their tools received.'''

    template_name = "project/member_summary_report.html"

    # build one row (a dictionary) for each member, alphabetically
    rows = []
    for member in Member.objects.order_by('lname', 'fname'):
        rows.append({
            'member': member,
            # related_name "tools" on Tool.owner
            'num_owned': member.tools.count(),
            # related_name "borrowed_tools" on Loan.borrower; only loans that
            # were Approved or Returned count as borrowing something
            'num_borrowed': member.borrowed_tools.filter(
                state__in=["Approved", "Returned"]).count(),
            # Member.get_avg_rating_received returns None with no reviews
            'avg_rating': member.get_avg_rating_received(),
        })

    context = {'rows': rows}
    return render(request, template_name, context=context)