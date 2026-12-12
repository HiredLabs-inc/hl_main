from django import template
from django.template.context import Context as Context
from django.template.loader import render_to_string
from django.template.loader_tags import BlockNode
from django.urls import reverse
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def breadcrumb(text, *args, **kwargs):
    """Render a breadcrumb: {% breadcrumb "text" url arg1 kwarg1='value' %}."""
    url, *rest_args = args or [""]
    href = reverse(url, args=rest_args, kwargs=kwargs) if url else None

    return mark_safe(render_to_string("breadcrumb.html", {"href": href, "text": text}))


@register.tag
def wrapper_if_block_has_content(parser, token):
    """Wrap a block in some HTML, or render nothing if the block is empty.

    A child template then defines only the block's content. block.super can't do
    this, because a parent can't check a child's block.

    Example:
        {% wrapper_if_block_has_content breadcrumbs %}
            <nav><ol>{% block breadcrumbs %}{% endblock %}</ol></nav>
        {% endwrapper %}
    """
    tag_name, wrapped_block_name = token.contents.split(None, 1)

    nodelist = parser.parse(("endwrapper",))

    wrapped_block = None
    for i, node in enumerate(nodelist):
        if isinstance(node, BlockNode) and node.name == wrapped_block_name:
            wrapped_block = nodelist[i]

    parser.delete_first_token()

    return WrapperNode(nodelist, wrapped_block)


class WrapperNode(template.Node):
    def __init__(self, nodelist, wrapped_block):
        self.nodelist = nodelist
        self.wrapped_block = wrapped_block

    def render(self, context):
        wrapped_block_rendered = self.wrapped_block.render(context)
        wrapped_block_has_content = wrapped_block_rendered.strip()
        if wrapped_block_has_content:
            return self.nodelist.render(context)
        return ""
