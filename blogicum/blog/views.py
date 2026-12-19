from django.shortcuts import render, get_object_or_404, redirect
from django.utils.timezone import now
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import Http404

from .models import Post, Category, Comment
from .forms import PostForm, CommentForm


POSTS_BY_PAGE = 10


def annotate_posts(queryset):
    """Подтянуть связанные объекты и посчитать комментарии на уровне БД."""
    return queryset.select_related(
        'author', 'category', 'location'
    ).annotate(comment_count=Count('comments')).order_by('-pub_date')


def get_published_posts():
    """
    Базовый queryset опубликованных постов.

    Отбирает посты, которые опубликованы, у которых
    категория опубликована; и дата публикации не позже текущего момента.
    """
    return Post.objects.filter(
        is_published=True,
        category__is_published=True,
        pub_date__lte=now(),
    ).select_related('author', 'category', 'location').order_by('-pub_date')


def paginate(request, queryset):
    """Вернуть page_obj для шаблона."""
    paginator = Paginator(queryset, POSTS_BY_PAGE)
    return paginator.get_page(request.GET.get('page'))


def index(request):
    """Главная страница блога."""
    page_obj = paginate(request, annotate_posts(get_published_posts()))
    context = {'page_obj': page_obj, 'post_list': page_obj}
    return render(request, 'blog/index.html', context)


def post_detail(request, post_id):
    post = get_object_or_404(
        annotate_posts(Post.objects.all()),
        pk=post_id,
    )
    is_author = (
        request.user.is_authenticated
        and post.author_id == request.user.id
    )
    is_visible = (
        post.is_published
        and post.category is not None
        and post.category.is_published
        and post.pub_date <= now()
    )
    if not is_visible and not is_author:
        raise Http404

    comments = post.comments.select_related('author')
    context = {
        'post': post,
        'form': CommentForm(),
        'comments': comments,
    }
    return render(request, 'blog/detail.html', context)


def category_posts(request, category_slug):
    """Страница категории."""
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    post_list = annotate_posts(
        get_published_posts().filter(category=category)
    )
    page_obj = paginate(request, post_list)
    context = {
        'category': category,
        'page_obj': page_obj,
        'post_list': page_obj,
    }
    return render(request, 'blog/category.html', context)


@login_required
def create_post(request):
    form = PostForm(
        request.POST or None,
        request.FILES or None,
    )
    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('profile', username=request.user.username)

    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)

    if post.author != request.user:
        return redirect('blog:post_detail', post_id=post.pk)

    form = PostForm(
        request.POST or None,
        request.FILES or None,
        instance=post,
    )
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post.pk)

    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)

    if post.author != request.user:
        return redirect('blog:post_detail', post_id=post.pk)

    if request.method == 'POST':
        post.delete()
        return redirect('profile', username=request.user.username)

    form = PostForm(instance=post)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def add_comment(request, post_id):
    """Создать комментарий. Пост и автор — из URL и сессии."""
    post = get_object_or_404(Post, pk=post_id)

    form = CommentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
        return redirect('blog:post_detail', post_id=post.pk)

    comments = post.comments.select_related('author')
    return render(request, 'blog/detail.html', {
        'post': post,
        'form': form,
        'comments': comments,
    })


@login_required
def edit_comment(request, post_id, comment_id):
    """Редактирование комментария. Только автор, только к своему посту."""
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id,
        author=request.user,
    )

    form = CommentForm(request.POST or None, instance=comment)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)

    return render(
        request,
        'blog/comment.html',
        {'form': form, 'comment': comment},
    )


@login_required
def delete_comment(request, post_id, comment_id):
    """Удаление комментария. GET — только подтверждение, POST — удаляет."""
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id,
        author=request.user,
    )

    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)

    return render(
        request,
        'blog/comment.html',
        {'comment': comment},
    )
