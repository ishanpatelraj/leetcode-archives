from leetcode_archive.api.client import LeetCodeClient
from leetcode_archive.auth.manager import Credentials
from leetcode_archive.config import AppConfig
from tests.fixtures.responses import SUBMISSION_LIST_PAGE_1, SUBMISSION_LIST_PAGE_2, make_response


class PagedSession:
    def __init__(self, pages):
        self.headers = {}
        self.cookies = type("C", (dict,), {"set": lambda self, k, v: self.__setitem__(k, v)})()
        self.pages = pages
        self.calls = 0

    def request(self, *args, **kwargs):
        resp = self.pages[min(self.calls, len(self.pages) - 1)]
        self.calls += 1
        return resp


def test_pagination_across_multiple_pages_and_termination():
    session = PagedSession([make_response(200, SUBMISSION_LIST_PAGE_1), make_response(200, SUBMISSION_LIST_PAGE_2)])
    client = LeetCodeClient(AppConfig(request_delay=0), Credentials("s", "c"), session=session)

    pages = list(client.iter_submission_pages())
    assert len(pages) == 2
    assert [s.submission_id for s in pages[0][3]] == ["1001", "1002"]
    assert [s.submission_id for s in pages[1][3]] == ["1003"]
    assert pages[1][2] is False


def test_repeated_cursor_and_repeated_page_stops_loop():
    repeated_cursor_page = {
        "data": {
            "submissionList": {
                "lastKey": "same_cursor",
                "hasNext": True,
                "submissions": SUBMISSION_LIST_PAGE_1["data"]["submissionList"]["submissions"],
            }
        }
    }
    session = PagedSession(
        [make_response(200, repeated_cursor_page), make_response(200, repeated_cursor_page)]
    )
    client = LeetCodeClient(AppConfig(request_delay=0), Credentials("s", "c"), session=session)
    pages = list(client.iter_submission_pages())
    assert len(pages) == 1
