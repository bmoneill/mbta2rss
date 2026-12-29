import io
import os
import sys
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from datetime import datetime
from email.utils import parsedate_to_datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))

from alerts import MarkdownOutputDriver, RSSOutputDriver

DATE = datetime.fromisoformat('2026-12-16T15:30:10-05:00')

""" Print one item (or none) using the given driver and return the output """
def get_output(driver, *item):
    out = io.StringIO()
    with redirect_stdout(out):
        driver.print_start()
        if item:
            driver.print_item(*item)
        driver.print_end()
    return out.getvalue()

class RSSTest(unittest.TestCase):
    def test_channel(self):
        driver = RSSOutputDriver('A & <B>', 'C & <D>', url='https://example.com/?a=1&b=<2>')
        rss = ET.fromstring(get_output(driver))
        self.assertEqual(rss.tag, 'rss')
        self.assertEqual(rss.get('version'), '2.0')
        self.assertEqual(rss.findtext('channel/title'), 'A & <B>')
        self.assertEqual(rss.findtext('channel/description'), 'C & <D>')
        self.assertEqual(rss.findtext('channel/link'), 'https://example.com/?a=1&b=<2>')
        self.assertEqual(rss.findtext('channel/language'), 'en-us')

    def test_item(self):
        rss = ET.fromstring(get_output(RSSOutputDriver(), 'Q & <A>', 'Long & <header>',
            'Desc & <b>\nLine 2', 'Effect: DELAY', DATE, ['x & y'], '123'))
        item = rss.find('channel/item')
        self.assertEqual(item.findtext('title'), 'Q & <A>')
        self.assertEqual(item.findtext('category'), 'x & y')
        self.assertEqual(item.findtext('guid'), '123')
        self.assertEqual(item.find('guid').get('isPermaLink'), 'false')

        # the description is HTML inside of a single text node
        self.assertEqual(len(item.find('description')), 0)
        self.assertEqual(item.findtext('description'), '<p>Long &amp; &lt;header&gt;</p>'
            '<p>Effect: DELAY</p><pre>Desc &amp; &lt;b&gt;\nLine 2</pre>')

    def test_date(self):
        rss = ET.fromstring(get_output(RSSOutputDriver(), 'a', 'b', 'c', 'd', DATE))
        date = rss.findtext('channel/item/pubDate')
        self.assertEqual(date, 'Wed, 16 Dec 2026 15:30:10 -0500')
        self.assertEqual(parsedate_to_datetime(date), DATE)

    def test_missing_fields(self):
        rss = ET.fromstring(get_output(RSSOutputDriver(), 'a', 'b'))
        self.assertIsNone(rss.find('channel/item/pubDate'))
        self.assertEqual(rss.findtext('channel/item/description'), '<p>b</p>')

    def test_illegal_characters(self):
        driver = RSSOutputDriver('a\x00b\ud800')
        rss = ET.fromstring(get_output(driver, 'c\x0bd\x1b', 'e\ufffe\tf', 'caf\u00e9 \U0001f687'))
        self.assertEqual(rss.findtext('channel/title'), 'ab')
        self.assertEqual(rss.findtext('channel/item/title'), 'cd')
        self.assertEqual(rss.findtext('channel/item/description'),
            '<p>e\tf</p><pre>caf\u00e9 \U0001f687</pre>')

class MarkdownTest(unittest.TestCase):
    def test_item(self):
        output = get_output(MarkdownOutputDriver('Title', 'Desc'), 'Short', 'Long', 'x\ny',
            'Effect: DELAY', DATE)
        self.assertEqual(output,
            '# Title\nDesc\n## Short (added 12-16-2026 03:30 PM)\nLong\n\nEffect: DELAY\n\nx\n\ny\n\n\n')

    def test_missing_date(self):
        output = get_output(MarkdownOutputDriver('Title', 'Desc'), 'Short', 'Long')
        self.assertIn('## Short\nLong\n', output)

if __name__ == '__main__':
    unittest.main()
