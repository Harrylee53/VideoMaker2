import getpass
import logging
import os
import re
import threading

logger = logging.getLogger(__name__)

import praw
from praw.models import MoreComments
from prawcore.exceptions import ResponseException

from utils import settings
from utils.console import print_step, print_substep
from utils.subreddit import get_subreddit_undone
from utils.videos import check_done
from utils.voice import sanitize_text

# Global session tracking for processed threads
_session_processed_threads = threading.local()


def get_subreddit_threads(POST_ID: str):
    """
    Returns a list of threads from the AskReddit subreddit.
    """

    print_substep("Logging into Reddit.")

    content = {}
    reddit_config = settings.get_reddit_settings()
    reddit_creds = dict(reddit_config.get("creds", {}))
    for key in ("client_id", "client_secret", "username", "password"):
        override = os.getenv(f"VIDEOMAKER2_REDDIT_{key.upper()}")
        if override:
            reddit_creds[key] = override
    reddit_thread = reddit_config.get("thread", {})
    ai_config = settings.get_ai_settings()
    app_settings = settings.get_app_settings()

    if reddit_creds.get("2fa"):
        print("\nEnter your two-factor authentication code from your authenticator app.\n")
        code = getpass.getpass("> ")
        print()
        pw = reddit_creds.get("password")
        passkey = f"{pw}:{code}"
    else:
        passkey = reddit_creds.get("password")
    username = reddit_creds.get("username")
    if str(username).casefold().startswith("u/"):
        username = username[2:]
    try:
        reddit = praw.Reddit(
            client_id=reddit_creds.get("client_id"),
            client_secret=reddit_creds.get("client_secret"),
            user_agent="Accessing Reddit threads",
            username=username,
            passkey=passkey,
            check_for_async=False,
        )
    except ResponseException as e:
        if e.response.status_code == 401:
            print("Invalid credentials - please check them in config.toml")
    except Exception as e:
        logger.error(f"Failed to authenticate with Reddit: {e}")
        raise

    # Ask user for subreddit input
    print_step("Getting subreddit threads...")
    similarity_score = 0
    subreddit_override = os.getenv("VIDEOMAKER2_SUBREDDIT_OVERRIDE", "").strip()
    if subreddit_override:
        subreddit_choice = re.sub(r"^r/", "", subreddit_override, flags=re.IGNORECASE)
        print_substep(f"Using campaign subreddit: r/{subreddit_choice}")
        subreddit = reddit.subreddit(subreddit_choice)
    elif not reddit_thread.get("subreddit"):
        # note to user. you can have multiple subreddits via reddit.subreddit("redditdev+learnpython")
        try:
            subreddit = reddit.subreddit(
                re.sub(r"r\/", "", input("What subreddit would you like to pull from? "))
                # removes the r/ from the input
            )
        except ValueError:
            subreddit = reddit.subreddit("askreddit")
            print_substep("Subreddit not defined. Using AskReddit.")
    else:
        sub = reddit_thread.get("subreddit")
        print_substep(f"Using subreddit: r/{sub} from TOML config")
        subreddit_choice = sub
        if str(subreddit_choice).casefold().startswith("r/"):  # removes the r/ from the input
            subreddit_choice = subreddit_choice[2:]
        subreddit = reddit.subreddit(subreddit_choice)

    if POST_ID:  # would only be called if there are multiple queued posts
        submission = reddit.submission(id=POST_ID)

    elif (
        reddit_thread.get("post_id")
        and len(str(reddit_thread.get("post_id")).split("+")) == 1
    ):
        submission = reddit.submission(id=reddit_thread.get("post_id"))
    elif ai_config.get("ai_similarity_enabled"):  # ai sorting based on comparison
        try:
            from utils.ai_methods import sort_by_similarity

            threads = subreddit.hot(limit=50)
            keywords = ai_config.get("ai_similarity_keywords", "").split(",")
            keywords = [keyword.strip() for keyword in keywords]
            keywords_print = ", ".join(keywords)
            print(f"Sorting threads by similarity to the given keywords: {keywords_print}")
            threads, similarity_scores = sort_by_similarity(threads, keywords)
            submission, similarity_score = get_subreddit_undone(
                threads, subreddit, similarity_scores=similarity_scores
            )
        except ImportError:
            logger.warning(
                "AI similarity dependencies are unavailable; using Reddit hot ranking instead."
            )
            threads = subreddit.hot(limit=50)
            submission = get_subreddit_undone(threads, subreddit)
    else:
        threads = subreddit.hot(limit=50)
        submission = get_subreddit_undone(threads, subreddit)

    if submission is None:
        return get_subreddit_threads(POST_ID)  # submission already done. rerun

    elif not submission.num_comments and app_settings.get("storymode") == "false":
        print_substep("No comments found. Skipping.")
        exit()

    submission = check_done(submission)  # double-checking

    upvotes = submission.score
    ratio = submission.upvote_ratio * 100
    num_comments = submission.num_comments
    threadurl = f"https://new.reddit.com/{submission.permalink}"

    print_substep(f"Video will be: {submission.title} :thumbsup:", style="bold green")
    print_substep(f"Thread url is: {threadurl} :thumbsup:", style="bold green")
    print_substep(f"Thread has {upvotes} upvotes", style="bold blue")
    print_substep(f"Thread has a upvote ratio of {ratio}%", style="bold blue")
    print_substep(f"Thread has {num_comments} comments", style="bold blue")
    if similarity_score:
        print_substep(
            f"Thread has a similarity score up to {round(similarity_score * 100)}%",
            style="bold blue",
        )

    content["thread_url"] = threadurl
    content["thread_title"] = submission.title
    content["thread_id"] = submission.id
    content["is_nsfw"] = submission.over_18
    content["comments"] = []
    if app_settings.get("storymode"):
        if app_settings.get("storymodemethod") == 1:
            from utils.posttextparser import posttextparser

            content["thread_post"] = posttextparser(submission.selftext)
        else:
            content["thread_post"] = submission.selftext
    else:
        for top_level_comment in submission.comments:
            if isinstance(top_level_comment, MoreComments):
                continue

            if top_level_comment.body in ["[removed]", "[deleted]"]:
                continue  # # see https://github.com/JasonLovesDoggo/RedditVideoMakerBot/issues/78
            if not top_level_comment.stickied:
                sanitised = sanitize_text(top_level_comment.body)
                if not sanitised or sanitised == " ":
                    continue
                if len(top_level_comment.body) <= int(
                    reddit_thread.get("max_comment_length", 500)
                ):
                    if len(top_level_comment.body) >= int(
                        reddit_thread.get("min_comment_length", 1)
                    ):
                        if (
                            top_level_comment.author is not None
                            and sanitize_text(top_level_comment.body) is not None
                        ):  # if errors occur with this change to if not.
                            content["comments"].append(
                                {
                                    "comment_body": top_level_comment.body,
                                    "comment_url": top_level_comment.permalink,
                                    "comment_id": top_level_comment.id,
                                }
                            )

    print_substep("Received subreddit threads Successfully.", style="bold green")
    return content
