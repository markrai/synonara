![Logo Alt Text](logo.png)

# Synonara


# Why?

You're ready to migrate from Synology photos to something better, but your photos directory is filled with rogue metadata, and other non-media. This utility scans your media library, generates an index to help identify all the junk, and let's you finally say goodbye.

## Quick Start

```bash
# Generate index.html
python synonara.py

# Preview junk files (dry run)
python synonara.py --delete

# Delete junk files (careful!)
python synonara.py --delete --dry-run=False
```

## What It Does

- Scans all directories recursively
- Generates `index.html` with file browser and statistics
- Identifies junk files (Thumbs.db, @eaDir, Synology metadata, etc.)
- Saves statistics to `library_stats.json`

## Output

- `index.html` - Interactive web interface to browse files
- `library_stats.json` - Statistics and file information

Open `index.html` in your browser to explore your library.

