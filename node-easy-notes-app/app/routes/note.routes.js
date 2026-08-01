const express = require('express');
const router = express.Router();
const notes = require('../controllers/note.controller.js');

// Create a new Note
router.post('/notes', notes.create);

// Retrieve all Notes
router.get('/notes', notes.findAll);

// Search/filter notes by free text (q), tags, category, pin status, archive status, etc.
router.get('/notes/search', notes.search);

// Retrieve a single Note with noteId
router.get('/notes/:noteId', notes.findOne);

// Update a Note with noteId
router.put('/notes/:noteId', notes.update);

// Delete a Note with noteId
router.delete('/notes/:noteId', notes.delete);

module.exports = router;
