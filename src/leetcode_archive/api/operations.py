GRAPHQL_PATH = "/graphql/"
REST_SUBMISSIONS_PATH = "/api/submissions/"

GLOBAL_DATA_QUERY = """
query globalData {
  userStatus {
    userId
    username
    isSignedIn
    isPremium
  }
}
""".strip()

SUBMISSION_LIST_QUERY = """
query Submissions($offset: Int!, $limit: Int!, $lastKey: String, $questionSlug: String) {
  submissionList(offset: $offset, limit: $limit, lastKey: $lastKey, questionSlug: $questionSlug) {
    lastKey
    hasNext
    submissions {
      id
      title
      titleSlug
      statusDisplay
      lang
      runtime
      timestamp
      url
      isPending
      memory
    }
  }
}
""".strip()

SUBMISSION_DETAILS_QUERY = """
query submissionDetails($submissionId: Int!) {
  submissionDetails(submissionId: $submissionId) {
    code
    runtime
    runtimeDisplay
    memory
    memoryDisplay
    runtimePercentile
    memoryPercentile
    statusCode
    timestamp
    lang {
      name
      verboseName
    }
    question {
      questionId
      questionFrontendId
      title
      titleSlug
      difficulty
    }
  }
}
""".strip()

QUESTION_DATA_QUERY = """
query questionData($titleSlug: String!) {
  question(titleSlug: $titleSlug) {
    questionId
    questionFrontendId
    title
    titleSlug
    difficulty
    isPaidOnly
    topicTags {
      name
      slug
    }
  }
}
""".strip()
