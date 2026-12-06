import json
from typing import Any

import requests


def make_response(
    status_code: int = 200,
    json_data: Any = None,
    text: str | None = None,
    headers: dict[str, str] | None = None,
    url: str = "https://leetcode.com/graphql/",
    history: list[requests.Response] | None = None,
) -> requests.Response:
    resp = requests.Response()
    resp.status_code = status_code
    resp.url = url
    resp.headers.update(headers or {"Content-Type": "application/json"})
    if history is not None:
        resp.history = history
    if json_data is not None:
        resp._content = json.dumps(json_data).encode("utf-8")
    elif text is not None:
        resp._content = text.encode("utf-8")
    else:
        resp._content = b""
    return resp


VALID_GLOBAL_DATA = {
    "data": {
        "userStatus": {
            "userId": 99999,
            "username": "sample_user",
            "isSignedIn": True,
            "isPremium": False,
        }
    }
}

UNAUTHENTICATED_GLOBAL_DATA = {
    "data": {
        "userStatus": {
            "userId": None,
            "username": None,
            "isSignedIn": False,
            "isPremium": False,
        }
    }
}

SUBMISSION_LIST_PAGE_1 = {
    "data": {
        "submissionList": {
            "lastKey": "cursor_1",
            "hasNext": True,
            "submissions": [
                {
                    "id": "1001",
                    "title": "Two Sum",
                    "titleSlug": "two-sum",
                    "statusDisplay": "Accepted",
                    "lang": "cpp",
                    "runtime": "4 ms",
                    "timestamp": "1735689600",
                    "url": "/submissions/detail/1001/",
                    "isPending": "Not Pending",
                    "memory": "12.4 MB",
                },
                {
                    "id": "1002",
                    "title": "Two Sum",
                    "titleSlug": "two-sum",
                    "statusDisplay": "Wrong Answer",
                    "lang": "python3",
                    "runtime": "N/A",
                    "timestamp": "1735689500",
                    "url": "/submissions/detail/1002/",
                    "isPending": "Not Pending",
                    "memory": "N/A",
                },
            ],
        }
    }
}

SUBMISSION_LIST_PAGE_2 = {
    "data": {
        "submissionList": {
            "lastKey": None,
            "hasNext": False,
            "submissions": [
                {
                    "id": "1003",
                    "title": "Valid Parentheses",
                    "titleSlug": "valid-parentheses",
                    "statusDisplay": "Time Limit Exceeded",
                    "lang": "java",
                    "runtime": "N/A",
                    "timestamp": "1735689400",
                    "url": "/submissions/detail/1003/",
                    "isPending": "Not Pending",
                    "memory": "N/A",
                }
            ],
        }
    }
}

SUBMISSION_DETAILS_MAP = {
    1001: {
        "data": {
            "submissionDetails": {
                "code": "class Solution {\npublic:\n    vector<int> twoSum(vector<int>& nums, int target) { return {}; }\n};\n",
                "runtime": 4,
                "runtimeDisplay": "4 ms",
                "memory": 12400000,
                "memoryDisplay": "12.4 MB",
                "runtimePercentile": 85.5,
                "memoryPercentile": 62.1,
                "statusCode": 10,
                "timestamp": 1735689600,
                "lang": {"name": "cpp", "verboseName": "C++"},
                "question": {
                    "questionId": "1",
                    "questionFrontendId": "1",
                    "title": "Two Sum",
                    "titleSlug": "two-sum",
                    "difficulty": "Easy",
                },
            }
        }
    },
    1002: {
        "data": {
            "submissionDetails": {
                "code": "class Solution:\n    def twoSum(self, nums, target):\n        return []\n",
                "runtime": None,
                "runtimeDisplay": None,
                "memory": None,
                "memoryDisplay": None,
                "runtimePercentile": None,
                "memoryPercentile": None,
                "statusCode": 11,
                "timestamp": 1735689500,
                "lang": {"name": "python3", "verboseName": "Python3"},
                "question": {
                    "questionId": "1",
                    "questionFrontendId": "1",
                    "title": "Two Sum",
                    "titleSlug": "two-sum",
                    "difficulty": "Easy",
                },
            }
        }
    },
    1003: {
        "data": {
            "submissionDetails": {
                "code": "class Solution { public boolean isValid(String s) { return false; } }\n",
                "runtime": None,
                "memory": None,
                "runtimePercentile": None,
                "memoryPercentile": None,
                "statusCode": 14,
                "timestamp": 1735689400,
                "lang": {"name": "java", "verboseName": "Java"},
                "question": {
                    "questionId": "20",
                    "questionFrontendId": "20",
                    "title": "Valid Parentheses",
                    "titleSlug": "valid-parentheses",
                    "difficulty": "Easy",
                },
            }
        }
    },
}

QUESTION_DATA_MAP = {
    "two-sum": {
        "data": {
            "question": {
                "questionId": "1",
                "questionFrontendId": "1",
                "title": "Two Sum",
                "titleSlug": "two-sum",
                "difficulty": "Easy",
                "isPaidOnly": False,
                "topicTags": [{"name": "Array", "slug": "array"}, {"name": "Hash Table", "slug": "hash-table"}],
            }
        }
    },
    "valid-parentheses": {
        "data": {
            "question": {
                "questionId": "20",
                "questionFrontendId": "20",
                "title": "Valid Parentheses",
                "titleSlug": "valid-parentheses",
                "difficulty": "Easy",
                "isPaidOnly": False,
                "topicTags": [{"name": "String", "slug": "string"}, {"name": "Stack", "slug": "stack"}],
            }
        }
    },
}
