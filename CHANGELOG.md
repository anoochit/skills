# Changelog

All notable changes to this project will be documented in this file.

## [1.1.0] - 2026-12-30

### Changed
- Standardized `SKILL.md` frontmatter across all 30 skills to use only `name` and `description` (removing non-standard keys such as `version`, `author`, `category`, `tags`, `triggers`, `references`, `license`, `compatibility`, and `metadata` from `arxiv-search`, `bisac-categorizer`, `blockframe-video`, `book-promo-writer`, `mermaid-figures`, `mintlify`, `play-books-pricing`, and `wiki-curator`).
- Added explicit `Use when` trigger clauses to `calculator`, `create-blog-post`, `find-skills`, and `technical-book-writer`.
- Fixed an unclosed Python code block in `calculator/SKILL.md`.
