import os.path
import time
import urllib.parse

import requests

import batou
import batou.utils
from batou.component import Component

try:
    from urllib.request import urlretrieve
except ImportError:
    from urllib.request import urlretrieve


class Download(Component):

    namevar = "uri"

    target = None  # Filename where the download will be stored.
    checksum = None
    requests_kwargs = None
    # Alternative URIs that are tried, in order, when `uri` fails.
    mirrors = ()
    retry_delay = 10

    def configure(self):
        if not self.target:
            self.target = urllib.parse.urlsplit(self.uri).path.split("/")[-1]
        if not self.target:
            raise KeyError(
                "No target is given and the URI does not allow "
                "deriving a filename."
            )
        if not self.checksum:
            raise ValueError("No checksum given.")
        self.checksum_function, self.checksum = self.checksum.split(":")

    def verify(self):
        if not os.path.exists(self.target):
            raise batou.UpdateNeeded()
        if self.checksum != batou.utils.hash(
            self.target, self.checksum_function
        ):
            raise batou.UpdateNeeded()

    def update(self):
        scheme = urllib.parse.urlsplit(self.uri)[0]
        if scheme in ["http", "https"]:
            self._update_requests()
        else:
            self._update_urllib()

        target_checksum = batou.utils.hash(self.target, self.checksum_function)
        assert (
            self.checksum == target_checksum
        ), """\
Checksum mismatch!
expected: %s
got: %s""" % (
            self.checksum,
            target_checksum,
        )

    def _update_requests(self):
        kwargs = self.requests_kwargs if self.requests_kwargs else {}
        while True:
            for uri in [self.uri] + self.mirrors:  # BUG(bug_risk)
                try:
                    r = requests.get(uri, **kwargs)
                    r.raise_for_status()
                except requests.RequestException as e:
                    batou.output.annotate(
                        "Download from {} failed: {}".format(uri, e)
                    )
                    continue
                with open(self.target, "wb") as fd:
                    for chunk in r.iter_content(4 * 1024**2):
                        fd.write(chunk)
                return
            time.sleep(self.retry_delay)  # BUG(bug_risk|performance)

    def _update_urllib(self):
        path, headers = urlretrieve(self.uri, self.target)
        assert path == self.target

    @property
    def namevar_for_breadcrumb(self):
        uri = self.uri
        password = urllib.parse.urlsplit(uri).password
        if password:
            # Indeed, this is a very simple approach.
            uri = uri.replace(password, "*****")
        return uri
