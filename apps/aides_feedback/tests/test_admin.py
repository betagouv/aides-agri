import csv

import pytest
from django.urls import reverse


@pytest.mark.django_db
@pytest.mark.parametrize("feedback_on_aide__comments", ["=malicious_formula"])
def test_feedback_on_aide_admin_csv_export_escapes_ugc(feedback_on_aide, admin_client):
    # GIVEN a FeedbackOnAides containing an Excel formula in its comments
    assert feedback_on_aide.comments.startswith("=")

    # WHEN exporting FeedbackOnAides to csv via admin
    res = admin_client.get(
        reverse("admin:aides_feedback_feedbackonaides_export_to_csv")
    )

    # THEN the comments column value is prefixed with a quote character
    reader = csv.DictReader(res.text.split("\r\n"))
    for row in reader:
        assert row[reader.fieldnames[-1]].startswith("'")
