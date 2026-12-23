from unittest.mock import MagicMock

import pytest
from azure.core.exceptions import ResourceNotFoundError

import analyzer_client


@pytest.fixture
def storage_env(monkeypatch):
    monkeypatch.setenv("AZURE_STORAGE_ACCOUNT_NAME", "acct")
    monkeypatch.setenv("AZURE_STORAGE_CONTAINER_NAME", "files")
    monkeypatch.delenv("AZURE_STORAGE_BLOB_ENDPOINT", raising=False)
    monkeypatch.delenv("AZURE_STORAGE_ACCOUNT_KEY", raising=False)


@pytest.fixture
def blob_service(monkeypatch):
    service = MagicMock()
    monkeypatch.setattr(analyzer_client, "_blob_service_client", lambda account_url: service)
    return service


def test_upload_requires_account_and_container(monkeypatch):
    monkeypatch.delenv("AZURE_STORAGE_ACCOUNT_NAME", raising=False)
    monkeypatch.delenv("AZURE_STORAGE_CONTAINER_NAME", raising=False)

    with pytest.raises(analyzer_client.AnalyzerConfigError) as exc:
        analyzer_client.upload_pdf_to_blob_and_get_sas_url(b"%PDF", "roster.pdf")

    assert "AZURE_STORAGE_ACCOUNT_NAME" in str(exc.value)
    assert "AZURE_STORAGE_CONTAINER_NAME" in str(exc.value)
    assert "ACCOUNT_KEY" not in str(exc.value)


def test_upload_signs_sas_with_user_delegation_key(storage_env, blob_service, monkeypatch):
    blob_service.get_container_client.return_value.exists.return_value = True
    generate = MagicMock(return_value="sig=abc")
    monkeypatch.setattr(analyzer_client, "generate_blob_sas", generate)

    url = analyzer_client.upload_pdf_to_blob_and_get_sas_url(b"%PDF", "roster.pdf")

    kwargs = generate.call_args.kwargs
    assert kwargs["user_delegation_key"] is blob_service.get_user_delegation_key.return_value
    assert "account_key" not in kwargs
    assert kwargs["permission"].read and not kwargs["permission"].delete
    assert url.startswith("https://acct.blob.core.windows.net/files/incoming/")
    assert url.endswith("_roster.pdf?sig=abc")


def test_delete_uses_identity_not_sas(storage_env, blob_service):
    url = "https://acct.blob.core.windows.net/files/incoming/a%20b.pdf?sig=abc"

    assert analyzer_client.delete_blob_from_sas_url(url) is True

    blob_service.get_blob_client.assert_called_once_with("files", "incoming/a b.pdf")
    blob_service.get_blob_client.return_value.delete_blob.assert_called_once_with(delete_snapshots="include")


def test_delete_treats_missing_blob_as_success(storage_env, blob_service):
    blob_service.get_blob_client.return_value.delete_blob.side_effect = ResourceNotFoundError("gone")

    assert analyzer_client.delete_blob_from_sas_url(
        "https://acct.blob.core.windows.net/files/incoming/x.pdf?sig=abc"
    ) is True


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/files/incoming/x.pdf?sig=abc",
        "https://acct.blob.core.windows.net/other/incoming/x.pdf?sig=abc",
        "https://acct.blob.core.windows.net/files/",
    ],
)
def test_delete_refuses_foreign_urls(storage_env, blob_service, url):
    assert analyzer_client.delete_blob_from_sas_url(url) is False
    blob_service.get_blob_client.assert_not_called()
