from django.shortcuts import render, redirect
from .forms import SocialPostForm
from .models import SocialPost


def dashboard(request):

    if request.method == 'POST':

        form = SocialPostForm(request.POST, request.FILES)

        if form.is_valid():
            form.save()
            return redirect('dashboard')

    else:
        form = SocialPostForm()

    posts = SocialPost.objects.order_by('-scheduled_time')

    return render(request, 'dashboard.html', {
        'form': form,
        'posts': posts
    })