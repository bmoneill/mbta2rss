import html
import re
import xml.etree.ElementTree as ET
from email.utils import format_datetime

DEFAULT_TITLE = 'Unofficial MBTA Alert Feed'
DEFAULT_DESC = 'An unofficial feed for public transit alerts in the Boston area.'
DEFAULT_LANG = 'en-us'
DEFAULT_URL = 'https://github.com/bmoneill/mbta2rss'
DEFAULT_DATATYPE = 'alerts'

# Characters that are not allowed in XML 1.0, even when escaped
XML_ILLEGAL = re.compile('[^\t\n\r\u0020-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]')

class OutputDriver:
    """
    Base output driver class
    """
    def __init__(self, title=DEFAULT_TITLE, desc=DEFAULT_DESC,
            lang=DEFAULT_LANG, url=DEFAULT_URL):
        self.title = title
        self.desc = desc
        self.lang = lang
        self.url = url
    
    def print_start(self):
        pass

    def print_item(self, header, long_header='', desc='', effect='', date=None, categories=['default'], guid='',
            details=[], url=''):
        pass

    def print_end(self):
        pass

class MarkdownOutputDriver(OutputDriver):
    """
    Driver for printing Markdown output. This formats the data from the API
    to be semi-neatly displayed in basic Markdown.
    """
    def __init__(self, title=DEFAULT_TITLE, desc=DEFAULT_DESC,
            lang=DEFAULT_LANG, url=DEFAULT_URL):
        self.title = title
        self.desc = desc
        self.lang = lang
        self.url = url
    
    def print_start(self):
        """ Stuff to print before the main content """
        print('# ' + self.title)
        print(self.desc)

    def print_item(self, header, long_header='', desc='', effect='', date=None, categories=['default'], guid='',
            details=[], url=''):
        """ Format and print alert """
        if date != None:
            header += ' (added ' + date.strftime('%m-%d-%Y %I:%M %p') + ')'
        print('## ' + header)
        if url != '':
            details = details + ['More information: ' + url]
        for paragraph in [effect] + details:
            if paragraph != '':
                long_header += '\n\n' + paragraph
        print(long_header + '\n\n' + desc.replace('\n', '\n\n') + '\n\n')

class RSSOutputDriver:
    """
    Driver for printing RSS output. This formats the data from the API
    to be semi-neatly displayed as an RSS feed.
    """
    def __init__(self, title=DEFAULT_TITLE, desc=DEFAULT_DESC,
            lang=DEFAULT_LANG, url=DEFAULT_URL):
        self.title = title
        self.desc = desc
        self.lang = lang
        self.url = url
    
    """ Add an element containing text to the given parent element """
    def add_element(self, parent, tag, text, **attributes):
        element = ET.SubElement(parent, tag, attributes)
        element.text = XML_ILLEGAL.sub('', text)

    """ Create the feed and its channel, nothing is printed until print_end """
    def print_start(self):
        self.rss = ET.Element('rss', version='2.0')
        self.channel = ET.SubElement(self.rss, 'channel')
        self.add_element(self.channel, 'title', self.title)
        self.add_element(self.channel, 'description', self.desc)
        self.add_element(self.channel, 'language', self.lang)
        self.add_element(self.channel, 'link', self.url)

    """ Format alert and add it to the feed """
    def print_item(self, header, long_header='', desc='', effect='', date=None,
            categories=[], guid='', details=[], url=''):
        # this is HTML, it gets escaped again when the feed is printed
        content = ''
        for paragraph in [long_header, effect] + details:
            if paragraph != '':
                content += '<p>' + html.escape(paragraph) + '</p>'
        if desc != '':
            content += '<pre>' + html.escape(desc) + '</pre>'

        item = ET.SubElement(self.channel, 'item')
        self.add_element(item, 'title', header)
        self.add_element(item, 'description', content)
        if url != '':
            self.add_element(item, 'link', url)
        if date != None:
            self.add_element(item, 'pubDate', format_datetime(date))
        self.add_element(item, 'guid', guid, isPermaLink='false')
        for category in categories:
            self.add_element(item, 'category', category)

    """ Print the whole feed """
    def print_end(self):
        ET.indent(self.rss)
        print('<?xml version="1.0" encoding="utf-8"?>')
        print(ET.tostring(self.rss).decode())
