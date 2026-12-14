#!/bin/sh

gunicorn "server.app:factory()" -c settings/gunicorn.conf.py --workers 4
