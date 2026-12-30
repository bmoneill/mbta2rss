import email
import email.policy
import os
import subprocess
import unittest
from email.header import decode_header, make_header
from email.utils import getaddresses

HEADMAIL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'headmail')

""" Run headmail with the given arguments and input """
def run_headmail(*args, body='Body\n'):
    return subprocess.run([HEADMAIL] + list(args), input=body.encode(), capture_output=True)

""" Run headmail and parse the email it prints """
def get_email(*args, body='Body\n'):
    return email.message_from_bytes(run_headmail(*args, body=body).stdout, policy=email.policy.default)

class HeadmailTest(unittest.TestCase):
    def test_defaults(self):
        res = run_headmail('a@example.com', 'b@example.com')
        self.assertEqual((res.returncode, res.stderr), (0, b''))
        self.assertEqual(res.stdout.decode(), 'From: a@example.com\nTo: b@example.com\n'
            'Subject: Unofficial MBTA Alert Digest\nMIME-Version: 1.0\n'
            'Content-Type: text/plain; charset=utf-8\nContent-Transfer-Encoding: 8bit\n\nBody\n')

    def test_arguments(self):
        msg = get_email('a@example.com', 'b@example.com', '100% \\n', 'text/html')
        self.assertEqual(msg['Subject'], '100% \\n')
        self.assertEqual(msg.get_content_type(), 'text/html')

    def test_body(self):
        body = 'caf\u00e9 %s \\n\n\n.\n  \U0001f687\n'
        self.assertEqual(get_email('a@example.com', 'b@example.com', body=body).get_content(), body)

    def test_subject(self):
        for subject in ['Se\u00f1al', 'A_b = c? \u00e9', '\u00e9' * 100, 'a \U0001f687\u20ac' * 30]:
            res = run_headmail('a@example.com', 'b@example.com', subject)
            header = res.stdout.split(b'\nMIME-Version')[0]
            self.assertTrue(header.isascii())
            self.assertLessEqual(max(len(line) for line in header.split(b'\n')), 76)
            msg = email.message_from_bytes(res.stdout, policy=email.policy.default)
            self.assertEqual(msg['Subject'], subject)
            self.assertEqual(msg['Subject'].defects, ())

    def test_names(self):
        name = 'Jos\u00e9 N\u00fa\u00f1ez'
        for value, expected in [
                (name + ' <a@example.com>', [(name, 'a@example.com')]),
                ('"' + name + ', Jr." <a@example.com>', [(name + ', Jr.', 'a@example.com')]),
                (name + '<a@example.com>,b@example.com, "C, D" <c@example.com>, E F <e@example.com>',
                    [(name, 'a@example.com'), ('', 'b@example.com'), ('C, D', 'c@example.com'), ('E F', 'e@example.com')]),
                ('b@example.com, <c@example.com>, ' + name * 5 + ' <a@example.com>',
                    [('', 'b@example.com'), ('', 'c@example.com'), (name * 5, 'a@example.com')])]:
            res = run_headmail(value, value)
            self.assertTrue(res.stdout.isascii())
            msg = email.message_from_bytes(res.stdout)
            for header in ['From', 'To']:
                # the parser of the default policy adds spaces to long names in Python 3.11
                self.assertEqual([(str(make_header(decode_header(name))), address)
                    for name, address in getaddresses([msg[header]])], expected)

    def test_address_without_name(self):
        value = 'jos\u00e9@example.com, b@example.com'
        self.assertIn(('To: ' + value + '\n').encode(), run_headmail('a@example.com', value).stdout)

    def test_ascii_names(self):
        value = '"A \\"B\\", C" <a@example.com>,  b@example.com'
        self.assertIn(('To: ' + value + '\n').encode(), run_headmail('a@example.com', value).stdout)

    def test_empty_input(self):
        for body in ['', '\n\n']:
            res = run_headmail('a@example.com', 'b@example.com', body=body)
            self.assertEqual((res.returncode, res.stdout), (1, b''))
            self.assertNotEqual(res.stderr, b'')

    def test_bad_arguments(self):
        for args in [[], ['a@example.com'], ['a@example.com', 'b@example.com\nBcc: c@example.com']]:
            res = run_headmail(*args)
            self.assertEqual((res.returncode, res.stdout), (1, b''))
            self.assertNotEqual(res.stderr, b'')

if __name__ == '__main__':
    unittest.main()
