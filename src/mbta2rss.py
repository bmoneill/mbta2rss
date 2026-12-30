import sys
from datetime import datetime
import requests

API_URL = 'https://api-v3.mbta.com/'
API_TIMEOUT = 30 # seconds

""" Print an error message and exit """
def fail(message):
    print('mbta2rss: ' + message, file=sys.stderr)
    exit(1)

""" Sends a request to the API and return the list in the JSON output """
def retrieve_from_api(req, params, api_key=None):
    headers = {}
    if api_key:
        # use an API key for more requests per minute
        headers['x-api-key'] = api_key

    # don't print the exceptions themselves, they can contain the API key
    try:
        # don't follow redirects, the API key would be sent to the other host too
        res = requests.get(API_URL + req, params=params, headers=headers, timeout=API_TIMEOUT,
            allow_redirects=False)
    except requests.Timeout:
        fail('the API request timed out')
    except (requests.RequestException, ValueError) as e:
        fail('the API request failed (' + type(e).__name__ + ')')

    if res.status_code != 200:
        fail('the API returned HTTP status ' + str(res.status_code))

    try:
        output = res.json()
    except ValueError:
        fail('the API did not return JSON')

    if type(output) != dict or type(output.get('data')) != list:
        fail('the API did not return any data')

    return output['data']

""" Split a route list given by the user, and warn about routes that the API doesn't have """
def parse_routes(routes, api_key=None):
    routes = [route.strip() for route in routes.split(',') if route.strip() != '']
    if routes == []:
        fail('route list is empty')

    # only a warning, so that one bad route doesn't stop the whole feed
    known = [route['id'] for route in retrieve_from_api('routes', {'filter[id]': ','.join(routes)}, api_key)]
    for route in routes:
        if route not in known:
            print('mbta2rss: warning: unknown route: ' + route, file=sys.stderr)

    return routes

""" Check a time given by the user and return it in a format that the API accepts """
def format_time(time):
    if time == 'NOW':
        return time

    # the API ignores times it can't parse, and returns alerts for all times
    try:
        dt = datetime.fromisoformat(time)
    except ValueError:
        dt = None
    if dt == None or dt.tzinfo == None:
        fail('time must be NOW or an ISO 8601 time with a UTC offset')

    return dt.isoformat()

""" Format the first of the times that an alert is active, there can be hundreds of them """
def format_period(periods):
    period = 'Active:'
    for word, key in [('from', 'start'), ('until', 'end')]:
        if periods[0].get(key) != None:
            period += ' ' + word + ' ' + datetime.fromisoformat(periods[0][key]).strftime('%m-%d-%Y %I:%M %p')
    if len(periods) > 1:
        period += ' (and ' + str(len(periods) - 1) + ' more)'
    return period

""" Facilitates conversion of alerts from the JSON API into the desired format. """
def get_alerts(driver, route, time, api_key=None):
    params = {}

    if time != None:
        # only list alerts in effect at a given time
        params['filter[datetime]'] = format_time(time)
    if route != None:
        # filter to certain routes
        params['filter[route]'] = ','.join(parse_routes(route, api_key))

    # retrieve API result before printing anything
    alerts = retrieve_from_api('alerts', params, api_key)

    driver.print_start()
    for alert in alerts:
        attributes = alert['attributes']
        desc = ''
        effect = ''
        date = None
        categories = [] # TODO currently unused, how to implement?
        guid = alert['id']
        details = []
        url = attributes.get('url') or ''

        long_header = attributes.get('header') or ''
        header = attributes.get('short_header') or long_header # short_header can be empty

        if attributes.get('created_at') != None:
            date = datetime.fromisoformat(attributes['created_at'])

        if attributes.get('description') != None:
            desc = attributes['description'].replace('\r\n', '\n').replace('\r', '\n')

        if attributes.get('effect') != None:
            effect = 'Effect: ' + attributes['effect']

        if attributes.get('cause') not in [None, 'UNKNOWN_CAUSE']:
            details.append('Cause: ' + attributes['cause'])

        if attributes.get('severity') != None:
            details.append('Severity: ' + str(attributes['severity']) + ' of 10')

        if attributes.get('active_period'):
            details.append(format_period(attributes['active_period']))

        # print using given driver
        driver.print_item(header, long_header, desc, effect, date, categories, guid, details, url)

    driver.print_end()

"""
List stops for each route in a list (only works for Markdown, output
is hardcoded in that format currently).
"""
def get_stoplist(driver, routes, api_key=None):
    if routes == None:
        fail('route list must be provided when listing stops')

    # retrieve all API results before printing anything
    stoplists = []
    for route in parse_routes(routes, api_key):
        params = {'filter[route]': route}
        stoplists.append((route, retrieve_from_api('stops', params, api_key)))

    driver.print_start()
    for route, stoplist in stoplists:
        print("## Route: " + route)
        for stop in stoplist:
            print("* " + stop['attributes']['name'])
    driver.print_end()
