export interface ArtistSongInput {
  audio_url: string;
  title: string;
  genre: string[];
  mood: string[];
  note?: string | null;
}

export interface ArtistSubmissionRequest {
  artist_name: string;
  contact_email: string;
  artist_links: string[];
  songs: ArtistSongInput[];
  rights_attestation: boolean;
}

export interface ArtistSubmissionResponse {
  id: string;
  status: "pending";
  submitted_at: string;
  message: string;
}

export interface AudioUploadResponse {
  url: string;
}

export interface AdminArtistSong extends ArtistSongInput {
  added_to_channel: string | null;
  added_at: string | null;
}

export interface AdminArtistSubmission {
  id: string;
  artist_name: string;
  contact_email: string;
  artist_links: string[];
  songs: AdminArtistSong[];
  rights_attestation: boolean;
  status: "pending" | "approved" | "rejected";
  submitted_at: string;
  reviewed_at: string | null;
  reviewer_notes: string | null;
}
