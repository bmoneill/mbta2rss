import importlib.util
import io
import json
import os
import sys
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import requests

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
sys.path.insert(0, SRC)

# __main__ is already taken by the test runner, so load ours under another name
spec = importlib.util.spec_from_file_location('mbta2rss_main', os.path.join(SRC, '__main__.py'))
program = importlib.util.module_from_spec(spec)
spec.loader.exec_module(program)

KEY = 'secret-key'

ALERT = {
    'id': '123',
    'attributes': {
        'short_header': 'Short & <header>',
        'header': 'Long & <header>',
        'description': 'Some & <description>',
        'effect': 'DELAY',
        'created_at': '2026-12-16T10:30:10-05:00'
    }
}

""" Make an API response """
def response(body, status=200):
    res = requests.Response()
    res.status_code = status
    res.url = 'https://api-v3.mbta.com/alerts?api_key=' + KEY
    res._content = body.encode()
    return res

""" Make an API response containing the given list """
def data(*items):
    return response(json.dumps({'data': list(items)}))

""" Make an API response containing routes with the given IDs """
def routes(*ids):
    return data(*[{'id': route} for route in ids])

""" Make a stop """
def stop(name):
    return {'attributes': {'name': name}}

class ProgramTest(unittest.TestCase):
    """ Run the program with a fake API, sets self.get, self.out, self.err and self.status """
    def run_program(self, args, results, key=KEY):
        out = io.StringIO()
        err = io.StringIO()
        self.status = 0
        with mock.patch('requests.get', side_effect=results) as self.get, \
                mock.patch.object(sys, 'argv', ['mbta2rss'] + args), \
                mock.patch.dict(os.environ, {'API_KEY': key}), \
                redirect_stdout(out), redirect_stderr(err):
            try:
                program.main()
            except SystemExit as e:
                self.status = e.code
        self.out = out.getvalue()
        self.err = err.getvalue()

    """ Check that the program failed with one line on stderr and without printing the key """
    def assert_failed(self, message):
        self.assertEqual(self.status, 1)
        self.assertEqual(self.out, '')
        self.assertEqual(self.err, 'mbta2rss: ' + message + '\n')
        self.assertNotIn(KEY, self.err)

    def test_rss(self):
        self.run_program(['-T', 'A & B', '-D', '<C>', '-U', 'https://example.com/?a&b'], [data(ALERT)])
        self.assertEqual((self.status, self.err), (0, ''))
        channel = ET.fromstring(self.out).find('channel')
        self.assertEqual(channel.findtext('title'), 'A & B')
        self.assertEqual(channel.findtext('description'), '<C>')
        self.assertEqual(channel.findtext('link'), 'https://example.com/?a&b')
        self.assertEqual(channel.findtext('item/title'), 'Short & <header>')
        self.assertEqual(channel.findtext('item/guid'), '123')
        self.assertEqual(channel.findtext('item/pubDate'), 'Wed, 16 Dec 2026 10:30:10 -0500')
        self.assertEqual(channel.findtext('item/description'), '<p>Long &amp; &lt;header&gt;</p>'
            '<p>Effect: DELAY</p><pre>Some &amp; &lt;description&gt;</pre>')

    def test_markdown(self):
        self.run_program(['-o', 'md'], [data(ALERT)])
        self.assertEqual(self.status, 0)
        self.assertIn('## Short & <header> (added 12-16-2026 10:30 AM)\nLong & <header>\n', self.out)

    def test_details(self):
        attributes = {'header': 'Long', 'cause': 'MAINTENANCE', 'severity': 3, 'url': 'https://example.com/?a&b',
            'active_period': [{'start': '2026-12-30T07:00:00-05:00', 'end': '2026-12-31T03:00:00-05:00'}] * 3}
        alert = {'id': '1', 'attributes': attributes}
        period = 'Active: from 12-30-2026 07:00 AM until 12-31-2026 03:00 AM (and 2 more)'
        self.run_program([], [data(alert)])
        item = ET.fromstring(self.out).find('channel/item')
        self.assertEqual(item.findtext('link'), 'https://example.com/?a&b')
        self.assertEqual(item.findtext('description'),
            '<p>Long</p><p>Cause: MAINTENANCE</p><p>Severity: 3 of 10</p><p>' + period + '</p>')
        self.run_program(['-o', 'md'], [data(alert)])
        self.assertTrue(self.out.endswith('## Long\nLong\n\nCause: MAINTENANCE\n\nSeverity: 3 of 10\n\n' + period
            + '\n\nMore information: https://example.com/?a&b\n\n\n\n\n'))

    def test_empty_details(self):
        attributes = {'header': 'Long', 'cause': 'UNKNOWN_CAUSE', 'severity': None, 'url': None,
            'active_period': []}
        self.run_program([], [data({'id': '1', 'attributes': attributes})])
        item = ET.fromstring(self.out).find('channel/item')
        self.assertIsNone(item.find('link'))
        self.assertEqual(item.findtext('description'), '<p>Long</p>')

    def test_open_period(self):
        attributes = {'header': 'Long', 'severity': 0,
            'active_period': [{'start': '2026-12-30T07:00:00-05:00', 'end': None}]}
        self.run_program([], [data({'id': '1', 'attributes': attributes})])
        self.assertEqual(ET.fromstring(self.out).findtext('channel/item/description'),
            '<p>Long</p><p>Severity: 0 of 10</p><p>Active: from 12-30-2026 07:00 AM</p>')

    def test_line_endings(self):
        attributes = {'header': 'Long', 'description': 'a\r\nb\rc'}
        self.run_program(['-o', 'md'], [data({'id': '1', 'attributes': attributes})])
        self.assertTrue(self.out.endswith('## Long\nLong\n\na\n\nb\n\nc\n\n\n'))

    def test_empty_fields(self):
        attributes = {'short_header': '', 'header': 'Long', 'description': None, 'effect': None,
            'created_at': None}
        for args in [[], ['-o', 'md']]:
            self.run_program(args, [data({'id': '1', 'attributes': attributes},
                {'id': '2', 'attributes': {'header': 'Long'}})])
            self.assertEqual(self.status, 0)
        self.assertEqual(self.out.count('## Long\nLong\n'), 2)

    def test_empty_short_header(self):
        self.run_program([], [data({'id': '1', 'attributes': {'short_header': '', 'header': 'Long'}})])
        self.assertEqual(ET.fromstring(self.out).findtext('channel/item/title'), 'Long')

    def test_stops(self):
        self.run_program(['-d', 'stops', '-o', 'md', '-r', 'Red,Orange'],
            [routes('Red', 'Orange'), data(stop('Alewife'), stop('Davis')), data(stop('Oak Grove'))])
        self.assertEqual(self.status, 0)
        self.assertTrue(self.out.endswith(
            '## Route: Red\n* Alewife\n* Davis\n## Route: Orange\n* Oak Grove\n'))

    def test_request(self):
        self.run_program(['-r', 'Red,66', '-t', '2026-12-29T10:00:00+01:00'], [routes('Red', '66'), data()])
        args, kwargs = self.get.call_args
        self.assertEqual(kwargs['headers'], {'x-api-key': KEY})
        self.assertGreater(kwargs['timeout'], 0)
        self.assertFalse(kwargs['allow_redirects'])
        url = requests.Request('GET', args[0], params=kwargs['params']).prepare().url
        self.assertEqual(url, 'https://api-v3.mbta.com/alerts?filter%5Bdatetime%5D='
            '2026-12-29T10%3A00%3A00%2B01%3A00&filter%5Broute%5D=Red%2C66')

    def test_route_list(self):
        # spaces and empty routes are left out
        self.run_program(['-r', ' Red, Orange,,'], [routes('Red', 'Orange'), data()])
        self.assertEqual((self.status, self.err), (0, ''))
        self.assertEqual(self.get.call_args_list[0][1]['params'], {'filter[id]': 'Red,Orange'})
        self.assertEqual(self.get.call_args_list[1][1]['params'], {'filter[route]': 'Red,Orange'})
        self.run_program(['-d', 'stops', '-o', 'md', '-r', 'Red, '], [routes('Red'), data(stop('Alewife'))])
        self.assertEqual(self.get.call_count, 2)
        self.assertTrue(self.out.endswith('## Route: Red\n* Alewife\n'))

    def test_empty_route_list(self):
        for args in [[], ['-d', 'stops', '-o', 'md']]:
            self.run_program(args + ['-r', ' ,'], [])
            self.assert_failed('route list is empty')

    def test_unknown_route(self):
        self.run_program(['-r', 'Red,Orng'], [routes('Red'), data(ALERT)])
        self.assertEqual(self.status, 0)
        self.assertEqual(self.err, 'mbta2rss: warning: unknown route: Orng\n')
        self.assertEqual(ET.fromstring(self.out).findtext('channel/item/guid'), '123')

    def test_time(self):
        # the API ignores times without seconds, so they need to be added
        for time, expected in [('NOW', 'NOW'),
                ('2026-12-29T10:00-05:00', '2026-12-29T10:00:00-05:00'),
                ('2026-12-29 10:00:00Z', '2026-12-29T10:00:00+00:00')]:
            self.run_program(['-t', time], [data()])
            self.assertEqual(self.status, 0)
            self.assertEqual(self.get.call_args[1]['params'], {'filter[datetime]': expected})

    def test_bad_time(self):
        for time in ['garbage', 'now', '', '2026-12-29', '2026-12-29T10:00:00']:
            self.run_program(['-t', time], [])
            self.assert_failed('time must be NOW or an ISO 8601 time with a UTC offset')

    def test_no_key(self):
        self.run_program([], [data()], key='')
        self.assertEqual(self.get.call_args[1]['headers'], {})

    def test_http_error(self):
        for status in [302, 403, 429, 500]:
            self.run_program([], [response('{"errors": []}', status)])
            self.assert_failed('the API returned HTTP status ' + str(status))

    def test_request_errors(self):
        text = 'https://api-v3.mbta.com/alerts?api_key=' + KEY
        self.run_program([], [requests.ReadTimeout(text)])
        self.assert_failed('the API request timed out')
        self.run_program([], [requests.ConnectionError(text)])
        self.assert_failed('the API request failed (ConnectionError)')
        self.run_program([], [ValueError('Invalid header value ' + KEY)])
        self.assert_failed('the API request failed (ValueError)')

    def test_invalid_key(self):
        # requests puts the header value in the text of this exception
        real_get = requests.get
        self.run_program([], lambda *args, **kwargs: real_get(*args, **kwargs), key=KEY + '\nx')
        self.assert_failed('the API request failed (InvalidHeader)')

    def test_bad_output(self):
        self.run_program([], [response('<html></html>')])
        self.assert_failed('the API did not return JSON')
        for body in ['{"errors": []}', '{"data": null}', '[]', 'null']:
            self.run_program([], [response(body)])
            self.assert_failed('the API did not return any data')

    def test_stops_error(self):
        # the second route fails, so the first one should not be printed either
        self.run_program(['-d', 'stops', '-o', 'md', '-r', 'Red,Orange'],
            [routes('Red', 'Orange'), data(stop('Alewife')), response('', 429)])
        self.assert_failed('the API returned HTTP status 429')

    def test_bad_arguments(self):
        self.run_program(['-o', 'pdf'], [])
        self.assert_failed('no such output driver')
        self.run_program(['-d', 'trains'], [])
        self.assert_failed('no such data type')
        self.run_program(['-d', 'stops', '-o', 'md'], [])
        self.assert_failed('route list must be provided when listing stops')
        for args in [[], ['-o', 'rss']]:
            self.run_program(['-d', 'stops', '-r', 'Red'] + args, [])
            self.assert_failed('stop lists are only available in Markdown, use -o md')

    def test_help(self):
        self.run_program(['--help'], [])
        self.assertTrue(self.out.startswith('usage: mbta2rss [-h]'))

if __name__ == '__main__':
    unittest.main()
