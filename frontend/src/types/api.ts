/* Types for the responses the backend actually returns.
 *
 * The previous version of this file described a richer source object
 * (source_id, title, organization, url, topic, language, status) that the
 * backend has never returned. The backend returns the guideline section a
 * piece of evidence came from, so that is what a Source is.
 */

export interface Source {
  /** Section heading of the guideline the excerpt came from. */
  section_name: string;
  /** Section number inside that guideline. */
  section_number: string;
  /** The excerpt itself, as it was sent to the model. */
  text: string;
}

export interface ChatReply {
  /** The stored conversation this answer belongs to, or null when storage is off. */
  conversation_id: string | null;
  answer: string;
  sources: Source[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  body: string;
  reply?: ChatReply;
  timestamp?: string;
  isNewlyGenerated?: boolean;
}
