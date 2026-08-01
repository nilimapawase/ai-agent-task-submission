# EasyNotes Application

Build a Restful CRUD API for a simple Note-Taking application using Node.js, Express and MongoDB.

## Organizing & Searching Notes

Notes can be organized with **tags**, **categories**, **pinned status**, **archived status**, and **color themes**, and searched/filtered via flexible endpoints. These options are optional and fully backward compatible with existing clients.

### Note fields

- `title` (`string`, optional) — Note title (defaults to "Untitled Note").
- `content` (`string`, required) — Note content text.
- `tags` (`string[]`, optional) — Free-form labels the user can attach to a note, e.g. ["work", "urgent"]
- `category` (`string`, optional) — A single, optional grouping bucket for a note, e.g. "Work", "Personal", "Ideas".
- `isPinned` (`boolean`, optional) — whether the note is pinned to the top of lists (defaults to `false`).
- `isArchived` (`boolean`, optional) — whether the note is archived (defaults to `false`).
- `color` (`string`, optional) — Optional visual theme / color label (e.g. "yellow", "blue", "#ff0000").
- `folder` (`string`, optional) — Note folder/label for organization.

## Endpoints

### Create a note

`POST /notes` with JSON body containing note fields.

### Retrieve all notes

`GET /notes` - Retrieve all notes (optionally filtered by `category`, `tags`, `isPinned`, `isArchived`), sorted with pinned notes first.

### Search & filter notes

`GET /notes/search` - Search & filter notes. Parameters: `q` (free-text title/content search), `tags` (comma-separated), `tagMode` (`any` or `all`), `category`, `isPinned`, `isArchived`, `sortBy`, `order`, `limit`, `page`, `skip`.

### Retrieve a single note

`GET /notes/:noteId` - Retrieve a single note by ID.

### Update a note

`PUT /notes/:noteId` - Update a note by ID.

### Delete a note

`DELETE /notes/:noteId` - Delete a note by ID.

## Examples

### Create a note with tags, category, color, and pin status

curl -X POST http://localhost:3000/notes \
  -H "Content-Type: application/json" \
  -d '{"title": "My Note", "content": "This is my note.", "tags": ["work", "meeting"], "category": "Work", "color": "yellow", "folder": "My Folder"}'

### Search notes containing "roadmap"

curl "http://localhost:3000/notes/search?q=roadmap"

### Filter notes matching ALL specified tags ("work" AND "meeting")

curl "http://localhost:3000/notes/search?tags=work,meeting&tagMode=all"

### Search pinned notes only

curl "http://localhost:3000/notes/search?isPinned=true"
