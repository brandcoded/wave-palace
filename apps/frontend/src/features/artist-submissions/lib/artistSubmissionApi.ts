import type {
  ArtistSubmissionRequest,
  ArtistSubmissionResponse,
  AudioUploadResponse,
} from "@/features/artist-submissions/types/artistSubmission";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ||
  "http://localhost:8000";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function readError(res: Response, fallback: string): Promise<never> {
  try {
    const body = await res.json();
    // FastAPI validation errors send an array in `detail`, not a message.
    const message = typeof body.detail === "string" ? body.detail : fallback;
    throw new ApiError(message, res.status);
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(fallback, res.status);
  }
}

export async function uploadSongAudio(file: File): Promise<AudioUploadResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE_URL}/api/artist-submissions/upload-audio`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    return readError(res, "Failed to upload audio");
  }
  return (await res.json()) as AudioUploadResponse;
}

export async function submitArtistSongs(
  data: ArtistSubmissionRequest
): Promise<ArtistSubmissionResponse> {
  const res = await fetch(`${API_BASE_URL}/api/artist-submissions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) {
    return readError(res, "Failed to submit songs");
  }
  return (await res.json()) as ArtistSubmissionResponse;
}
