const Note = require('../models/note.model.js');

// Create and Save a new Note
exports.create = (req, res) => {
    // Validate request
    if (!req.body.content) {
        return res.status(400).send({ message: "Note content can not be empty" });
    }

    // Create a Note
    const note = new Note({
        title: req.body.title || "Untitled Note",
        content: req.body.content,
        tags: req.body.tags,
        category: req.body.category,
        isPinned: req.body.isPinned,
        isArchived: req.body.isArchived,
        color: req.body.color,
        folder: req.body.folder
    });

    // Save Note in the database
    note.save()
        .then(data => {
            res.send(data);
        }).catch(err => {
            res.status(500).send({
                message: err.message || "Some error occurred while creating the Note."
            });
        });
};

// Retrieve and return all notes from the database.
exports.findAll = (req, res) => {
    Note.find()
        .then(notes => {
            res.send(notes);
        }).catch(err => {
            res.status(500).send({
                message: err.message || "Some error occurred while retrieving notes."
            });
        });
};

// Find a single note with a noteId
exports.findOne = (req, res) => {
    Note.findById(req.params.noteId)
        .then(note => {
            if (!note) {
                return res.status(404).send({
                    message: "Note not found with id " + req.params.noteId
                });
            }
            res.send(note);
        }).catch(err => {
            if (err.kind === 'ObjectId') {
                return res.status(404).send({
                    message: "Note not found with id " + req.params.noteId
                });
            }
            return res.status(500).send({
                message: "Error retrieving note with id " + req.params.noteId
            });
        });
};

// Update a note identified by the noteId in the request
exports.update = (req, res) => {
    // Find note and update it with the request body
    Note.findByIdAndUpdate(req.params.noteId, {
        title: req.body.title || "Untitled Note",
        content: req.body.content,
        tags: req.body.tags,
        category: req.body.category,
        isPinned: req.body.isPinned,
        isArchived: req.body.isArchived,
        color: req.body.color,
        folder: req.body.folder
    }, { new: true })
        .then(note => {
            if (!note) {
                return res.status(404).send({
                    message: "Note not found with id " + req.params.noteId
                });
            }
            res.send(note);
        }).catch(err => {
            if (err.kind === 'ObjectId') {
                return res.status(404).send({
                    message: "Note not found with id " + req.params.noteId
                });
            }
            return res.status(500).send({
                message: "Error updating note with id " + req.params.noteId
            });
        });
};

// Delete a note with the specified noteId in the request
exports.delete = (req, res) => {
    Note.findByIdAndRemove(req.params.noteId)
        .then(note => {
            if (!note) {
                return res.status(404).send({
                    message: "Note not found with id " + req.params.noteId
                });
            }
            res.send({ message: "Note deleted successfully!" });
        }).catch(err => {
            if (err.kind === 'ObjectId' || err.name === 'NotFound') {
                return res.status(404).send({
                    message: "Note not found with id " + req.params.noteId
                });
            }
            return res.status(500).send({
                message: "Could not delete note with id " + req.params.noteId
            });
        });
};

// Search and filter notes.
exports.search = (req, res) => {
    let filter = {};
    let sortOption = {};

    if (req.query.q) {
        filter.$or = [
            { title: { $regex: req.query.q, $options: 'i' } },
            { content: { $regex: req.query.q, $options: 'i' } }
        ];
    }

    if (req.query.tags) {
        const tags = req.query.tags.split(',').map(t => t.trim());
        filter.tags = { $in: tags };
    }

    if (req.query.category) {
        filter.category = req.query.category;
    }

    if (req.query.isPinned) {
        filter.isPinned = req.query.isPinned === 'true';
    }

    if (req.query.isArchived) {
        filter.isArchived = req.query.isArchived === 'true';
    }

    if (req.query.folder) {
        filter.folder = req.query.folder;
    }

    if (req.query.sortBy) {
        sortOption[req.query.sortBy] = req.query.order === 'asc' ? 1 : -1;
    }

    let query = Note.find(filter).sort(sortOption);

    if (req.query.limit) {
        query = query.limit(parseInt(req.query.limit));
    }

    if (req.query.skip) {
        query = query.skip(parseInt(req.query.skip));
    }

    query.then(notes => {
        res.send(notes);
    }).catch(err => {
        res.status(500).send({
            message: err.message || "Some error occurred while searching notes."
        });
    });
};
