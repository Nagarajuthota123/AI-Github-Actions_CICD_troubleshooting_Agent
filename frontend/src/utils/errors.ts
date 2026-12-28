import axios from "axios";

export function formatFriendlyError(
  error: unknown,
  context: "github" | "ollama" | "database" | "general" = "general",
): string {
  if (axios.isAxiosError(error)) {
    const status = error.response?.status;
    const rawDetail = error.response?.data?.detail;
    const detail =
      typeof rawDetail === "string" && rawDetail.trim()
        ? rawDetail.trim()
        : null;

    if (error.code === "ECONNABORTED" || status === 504) {
      return detail
        ? `Request timed out: ${detail}`
        : "The request timed out. Local AI inference or GitHub may be taking longer than expected — please try again.";
    }

    if (error.code === "ERR_NETWORK" || !error.response) {
      return "Unable to reach the FastAPI backend. Confirm that Docker Compose or the backend server is running on port 8000.";
    }

    if (status === 401) {
      return (
        detail ||
        "GitHub authentication failed. Verify that GITHUB_TOKEN is set correctly in your .env file."
      );
    }

    if (status === 403) {
      return (
        detail ||
        "Access denied by GitHub. Check that your token has read access to this repository and its Actions workflows."
      );
    }

    if (status === 404) {
      return detail || "The requested resource could not be found.";
    }

    if (status === 429) {
      return (
        detail ||
        "GitHub API rate limit exceeded. Wait a short moment before refreshing."
      );
    }

    if (status === 503) {
      if (context === "database") {
        return (
          detail ||
          "Database connection unavailable. Confirm your local PostgreSQL server is running and DATABASE_URL is configured."
        );
      }
      if (context === "ollama") {
        return (
          detail ||
          "Local Ollama server is unavailable. Confirm Ollama is running and the configured model is pulled."
        );
      }
      return detail || "A required backend service is currently unavailable.";
    }

    return detail || error.message || "An unexpected API error occurred.";
  }

  if (error instanceof Error) {
    return error.message;
  }

  return "An unexpected error occurred.";
}

export function formatTimestamp(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return parsed.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
