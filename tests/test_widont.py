import pytest
from django_extensions.templatetags.widont import widont, widont_html


class TestWidont:
    def test_widont_replaces_last_space_with_nbsp(self):
        result = widont('Test   me   out')
        assert result == 'Test   me&nbsp;out'

    def test_widont_with_trailing_spaces(self):
        result = widont('It works with trailing spaces too  ')
        assert result == 'It works with trailing spaces&nbsp;too  '

    def test_widont_no_effect_single_word(self):
        result = widont('NoEffect')
        assert result == 'NoEffect'

    def test_widont_two_words(self):
        result = widont('hello world')
        assert result == 'hello&nbsp;world'

    def test_widont_count_zero(self):
        result = widont('hello world', count=0)
        assert result == 'hello world'

    def test_widont_count_two(self):
        result = widont('one two three four', count=2)
        assert '&nbsp;' in result

    def test_widont_empty_string(self):
        result = widont('')
        assert result == ''


class TestWidontHtml:
    def test_widont_html_simple_heading(self):
        result = widont_html('<h2>Here is a simple  example  </h2> <p>Single</p>')
        assert result == '<h2>Here is a simple&nbsp;example  </h2> <p>Single</p>'

    def test_widont_html_mixed_tags(self):
        result = widont_html('<p>test me<br /> out</p><h2>Ok?</h2>Not in a p<p title="test me">and this</p>')
        assert '&nbsp;' in result

    def test_widont_html_leading_and_trailing_text(self):
        result = widont_html('leading text  <p>test me out</p>  trailing text')
        assert result == 'leading&nbsp;text  <p>test me&nbsp;out</p>  trailing&nbsp;text'

    def test_widont_html_empty_string(self):
        result = widont_html('')
        assert result == ''

    def test_widont_html_no_block_tags(self):
        result = widont_html('just some plain text here')
        assert '&nbsp;' in result

    def test_widont_html_paragraph(self):
        result = widont_html('<p>one two</p>')
        assert result == '<p>one&nbsp;two</p>'


@pytest.mark.skip(reason="Lines 68-71 are inside if __name__ == '__main__' block and cannot be reached via import")
def test_main_block_test_function():
    pass
