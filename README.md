# mbta2rss

[![Coverage Status](https://coveralls.io/repos/github/bmoneill/mbta2rss/badge.svg?branch=main)](https://coveralls.io/github/bmoneill/mbta2rss?branch=main)

This software utilizes the [MBTA API](https://www.mbta.com/developers/v3-api)
to grab alerts and stop lists for public transit routes in Greater
Boston.

## Features

* Generate an RSS feed containing alerts, neatly formatted.
* Only include certain routes.
* Allow the user to use an API key.
* Export alerts to Markdown.
* Only include alerts active at a certain time.
* Convert stop lists to Markdown format.

## Dependencies

* Python 3
* requests

## Installation

Install the Python dependencies (`make install` does not do this):

```shell
python3 -m pip install -r requirements.txt
```

Then run the following as root:

```shell
make install
```

This installs to `/usr/local` by default. Set `PREFIX` to install
somewhere else (`make PREFIX=/usr install`). To run the program without
installing it, use `python3 src [options]`.

The installed program uses the first `python3` in `$PATH`. Cron often has
a different `$PATH`, so it may find a Python without requests. Set
`PYTHON` to always use the one you have now
(`make PYTHON="$(command -v python3)" install`).

## Usage

### Basics

Run `mbta2rss >out.xml`. Then you can open the XML file in your
favorite RSS feed reader. An API key can be placed in the
environment variable `$API_KEY`. You can request one
[here](https://api-v3.mbta.com/).

### Options

* `-d datatype`: choose type of data to grab (alerts or stops, default is alerts,
  stops needs `-r` and `-o md`)
* `-o fmt`: Set output format (rss or md, default is rss).
* `-r routes`: Set route(s) to look for (comma separated)
* `-t time`: Set time filter to show alerts active at that time
  (default shows all times, "NOW" for alerts in effect now, must be in
  ISO 8601 time format with a UTC offset).
* `-T title`: document/feed title
* `-D description`: document/feed description
* `-U url`: upstream URL for RSS feed

### Use Cases

* Set up a cron job to update alerts feed every hour or so.
* Email alerts to you (for the route(s) you take or all routes).
* Post alerts on a webpage.
* View alerts in a RSS feed reader.

### Cron-based Alert Updater

Add the following to your crontab:

```crontab
0 * * * * API_KEY="$MYAPIKEY" /usr/local/bin/mbta2rss >$HOSTDIR/rss.tmp && mv $HOSTDIR/rss.tmp $HOSTDIR/rss.xml
```

The old feed is kept if `mbta2rss` fails.

### Emailing Digests

An example of emailing a Markdown-formatted digest using the `headmail` filter
script and [msmtp](https://marlam.de/msmtp/), where `$ACCOUNT` is an account in
your msmtp configuration:

```shell
API_KEY="$MYAPIKEY" mbta2rss -o md -r "Red,Green-E,66" -t "NOW" | headmail "$FROM" "$TO" | \
    msmtp -a "$ACCOUNT" -t
```

The recipient is read from the `To` header. `headmail` also takes an optional
subject and content type (default is `text/plain`). If `mbta2rss` fails,
`headmail` gets no input and prints no header, so no email is sent.

If you wanted to convert it to HTML first, a Markdown to HTML filter must be
used (like [smu](https://github.com/Gottox/smu)), and the content type must be
`text/html`. An empty subject means the default subject:

```shell
API_KEY="$MYAPIKEY" mbta2rss -o md -r "Red,Green-E,66" -t "NOW" | smu | \
    headmail "$FROM" "$TO" "" "text/html" | msmtp -a "$ACCOUNT" -t
```

### Publishing Alerts

It is possible to make a HTML webpage (no CSS included by default) for the web
using the Markdown output format and piping it into a Markdown to HTML filter.

```shell
API_KEY="$MYAPIKEY" mbta2rss -o md | smu >out.html
```

## Important Notes

1. Without an API key, you are limited to 20 calls per minute.
2. If you publish anything containing content related to this, make sure it is
   clear this is unofficial and not officially affiliated with the MBTA. They
   have a [license agreement](https://cdn.mbta.com/sites/default/files/2023-08/mbta-massdot-develop-license-agreement.pdf).
3. Green Line routes are differentiated like so: "Green-B", "Green-C", "Green-D", "Green-E"

## Bugs

No known bugs. If one is found, submit an issue, PR, or email me with
a description and/or patch.

## Contributing

Please feel free to contribute. Send patches via email or submit a pull request.

## License

Copyright (C) 2019-2025 Ben O'Neill <ben@oneill.sh>. License: MIT.
See LICENSE for more details.
