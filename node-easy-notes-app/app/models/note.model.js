const mongoose = require('mongoose');

const NoteSchema = mongoose.Schema({
    title: String,
    content: String,
    // Free-form labels the user can attach to a note, e.g. ["work", "urgent"].
    // Used to organize notes and to filter/search across them.
    tags: {
        type: [String],
        default: []
    },
    // A single, optional grouping bucket for a note, e.g. "Work", "Personal", "Ideas".
    category: {
        type: String,
        default: 'Uncategorized'
    },
    // Indicates whether the note is pinned to the top of lists.
    isPinned: {
        type: Boolean,
        default: false
    },
    // Indicates whether the note is archived.
    isArchived: {
        type: Boolean,
        default: false
    },
    // Optional visual theme / color label (e.g. "yellow", "blue", "#ff0000").
    color: {
        type: String,
        default: ''
    },
    folder: {
        type: String,
        default: ''
    }
}, {
    timestamps: true
});

// Normalize tags/category/color whenever a note is saved directly (new Note().save()),
// so data stays consistent regardless of entry point.
NoteSchema.pre('save', function (next) {
    if (Array.isArray(this.tags)) {
        this.tags = this.tags
            .filter(t => typeof t === 'string' && t.trim().length > 0)
            .map(t => t.trim().toLowerCase());
    }
    if (typeof this.category === 'string') {
        this.category = this.category.trim() || 'Uncategorized';
    }
    if (typeof this.color === 'string') {
        this.color = this.color.trim();
    }
    if (typeof this.folder === 'string') {
        this.folder = this.folder.trim();
    }
    next();
});

module.exports = mongoose.model('Note', NoteSchema);
