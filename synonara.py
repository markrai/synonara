#!/usr/bin/env python3
"""
Photo/Video Library Manager
Scans directories recursively, generates index.html, and identifies junk files for deletion.
"""

import os
import json
import zipfile
from pathlib import Path
from collections import defaultdict
from datetime import datetime
from html import escape
import mimetypes

# Junk file patterns and directories
JUNK_PATTERNS = {
    'files': [
        'Thumbs.db',
        '.DS_Store',
        'desktop.ini',
        '.localized',
    ],
    'extensions': [
        '.db',
        '.tmp',
        '.temp',
        '.cache',
    ],
    'directories': [
        '@eaDir',
        '.AppleDouble',
        '.Spotlight-V100',
        '.Trashes',
        '__MACOSX',
    ],
    'synology_patterns': [
        '@SynoEAStream',
        'SYNOINDEX_',
        'SYNOPHOTO_',
    ],
    'metadata_extensions': [
        '.json',  # Often metadata files
    ]
}

# Media file extensions (to distinguish from junk) - lowercase only since we compare with .lower()
MEDIA_EXTENSIONS = {
    '.jpg', '.jpeg',
    '.jfif',  # JPEG File Interchange Format
    '.png',
    '.gif',
    '.bmp',
    '.tif', '.tiff',
    '.heic',
    '.nef',
    '.cr2',
    '.raw',
    '.on1',  # ON1 Photo RAW
    # Additional image formats
    '.webp',
    '.svg',
    '.heif',
    '.dng',  # Adobe Digital Negative
    '.orf',  # Olympus RAW
    '.arw',  # Sony RAW
    '.psd',  # Adobe Photoshop
    '.xmp',  # Adobe metadata sidecar
    '.raf',  # Fujifilm RAW
    '.srw',  # Samsung RAW
    '.rw2',  # Panasonic RAW
    '.rwl',  # Leica RAW
    '.3fr',  # Hasselblad RAW
    '.ari',  # ARRIRAW
    '.bay',  # Casio RAW
    '.crw',  # Canon RAW (older format)
    '.cap',  # Phase One RAW
    '.data',  # Raw image data
    '.dcs',  # Kodak DCS
    '.dcr',  # Kodak DCR
    '.drf',  # Pentax RAW
    '.eip',  # Enhanced Image Package
    '.erf',  # Epson RAW
    '.fff',  # Imacon/Hasselblad RAW
    '.gpr',  # GoPro RAW
    '.iiq',  # Phase One RAW
    '.k25',  # Kodak K25
    '.kdc',  # Kodak KDC
    '.mdc',  # Minolta RAW
    '.mef',  # Mamiya RAW
    '.mos',  # Creo Leaf RAW
    '.mrw',  # Minolta RAW
    '.nrw',  # Nikon RAW (NEF variant)
    '.obm',  # Olympus RAW
    '.pef',  # Pentax RAW
    '.ptx',  # Pentax RAW
    '.pxn',  # Logitech RAW
    '.r3d',  # Red Digital Cinema RAW
    '.rwz',  # Rawzor compressed RAW
    '.sr2',  # Sony RAW
    '.srf',  # Sony RAW
    '.x3f',  # Sigma RAW
    # Video formats
    '.mp4',
    '.mov',
    '.avi',
    '.mkv',
    '.wmv',
    '.mpg', '.mpeg',
    '.3gp',
    '.webm',
    '.m4v',
}

# Utility's own files to ignore
UTILITY_FILES = {
    'synonara.py',
    'index.html',
    'library_stats.json',
    'readme.md',
    'README.md',
}

class LibraryScanner:
    def __init__(self, root_path):
        self.root_path = Path(root_path)
        self.stats = {
            'total_files': 0,
            'total_dirs': 0,
            'total_size': 0,
            'file_types': defaultdict(lambda: {'count': 0, 'size': 0}),
            'junk_files': [],
            'junk_dirs': [],
            'media_files': 0,
            'media_size': 0,
        }
        self.directory_tree = {}
        
    def is_junk_file(self, filepath):
        """Check if a file is considered junk."""
        name = filepath.name
        ext = filepath.suffix.lower() if filepath.suffix else ''
        
        # Check exact filename matches
        if name in JUNK_PATTERNS['files']:
            return True, 'System junk file'
        
        # Check Synology patterns (check if name starts with or contains pattern)
        for pattern in JUNK_PATTERNS['synology_patterns']:
            if pattern in name:
                return True, f'Synology metadata: {pattern}'
        
        # Check for Synology thumbnail files (files with no extension that might be metadata)
        # Also check if filename starts with SYNOPHOTO or SYNOINDEX
        if not ext or ext == 'no-ext':
            if name.startswith('SYNOPHOTO_') or name.startswith('SYNOINDEX_'):
                return True, 'Synology metadata file'
            # Check if it's in a path that suggests Synology metadata
            if '@eaDir' in str(filepath):
                return True, 'Synology @eaDir metadata'
        
        # Check if it's in a junk directory
        for part in filepath.parts:
            if part in JUNK_PATTERNS['directories']:
                return True, f'In junk directory: {part}'
        
        # If it's not a media file (image or video), it's junk
        if not self.is_media_file(filepath):
            return True, f'Not an image or video file: {ext if ext else "no extension"}'
        
        return False, None
    
    def is_junk_dir(self, dirpath):
        """Check if a directory is considered junk."""
        name = dirpath.name
        if name in JUNK_PATTERNS['directories']:
            return True
        return False
    
    def _scan_junk_directory(self, junk_dir_path):
        """Scan a junk directory and mark all its contents as junk."""
        try:
            if not junk_dir_path.exists() or not junk_dir_path.is_dir():
                return
            
            # Recursively scan the junk directory
            for root, dirs, files in os.walk(junk_dir_path):
                root_path = Path(root)
                
                # Process all files in the junk directory
                for file in files:
                    file_path = root_path / file
                    try:
                        size = file_path.stat().st_size
                        ext = file_path.suffix.lower() if file_path.suffix else 'no-ext'
                        
                        # All files in junk directories are junk
                        self.stats['total_files'] += 1
                        self.stats['total_size'] += size
                        self.stats['file_types'][ext]['count'] += 1
                        self.stats['file_types'][ext]['size'] += size
                        
                        # Mark as junk
                        reason = f'In junk directory: {junk_dir_path.name}'
                        self.stats['junk_files'].append({
                            'path': str(file_path.relative_to(self.root_path)),
                            'size': size,
                            'reason': reason
                        })
                    except (OSError, PermissionError) as e:
                        print(f"Error accessing {file_path}: {e}")
        except (OSError, PermissionError) as e:
            print(f"Error scanning junk directory {junk_dir_path}: {e}")
    
    def is_media_file(self, filepath):
        """Check if a file is a media file."""
        ext = filepath.suffix.lower() if filepath.suffix else ''
        return ext in MEDIA_EXTENSIONS
    
    def extract_zip_file(self, zip_path):
        """Extract a zip file to a folder named after the zip file, handling duplicate filenames by appending sequence numbers.
        Returns the path to the extraction directory. Skips extraction if already extracted."""
        try:
            # Create extraction directory named after the zip file (without .zip extension)
            zip_name = zip_path.stem  # filename without extension
            extract_dir = zip_path.parent / zip_name
            
            # Check if this zip has already been extracted
            # Look for existing extraction folders (could be zip_name, zip_name_1, zip_name_2, etc.)
            potential_dirs = [zip_path.parent / zip_name]
            sequence = 1
            while (zip_path.parent / f"{zip_name}_{sequence}").exists():
                potential_dirs.append(zip_path.parent / f"{zip_name}_{sequence}")
                sequence += 1
            
            # Check if any of these directories exist and have files
            for existing_dir in potential_dirs:
                if existing_dir.exists() and existing_dir.is_dir():
                    # Check if directory has files (not just empty)
                    if any(existing_dir.iterdir()):
                        print(f"  Skipping extraction - already extracted to {existing_dir.relative_to(self.root_path)}")
                        return 0, existing_dir
            
            # Handle duplicate folder names for new extraction
            sequence = 1
            while extract_dir.exists():
                extract_dir = zip_path.parent / f"{zip_name}_{sequence}"
                sequence += 1
            
            # Create the extraction directory
            extract_dir.mkdir(parents=True, exist_ok=True)
            extracted_count = 0
            
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                # Get list of files in zip
                file_list = zip_ref.namelist()
                
                for member_name in file_list:
                    # Skip directories
                    if member_name.endswith('/') or member_name.endswith('\\'):
                        continue
                    
                    # Normalize the path and prevent path traversal
                    # Remove any leading slashes or dots
                    safe_name = member_name.lstrip('/\\').replace('..', '').replace(':', '')
                    if not safe_name:
                        continue
                    
                    # Get the target file path within the extraction directory
                    target_path = extract_dir / safe_name
                    
                    # Handle duplicate filenames
                    if target_path.exists():
                        # File already exists, append sequence number
                        base_name = target_path.stem
                        extension = target_path.suffix
                        parent_dir = target_path.parent
                        sequence = 1
                        
                        while target_path.exists():
                            new_name = f"{base_name}_{sequence}{extension}"
                            target_path = parent_dir / new_name
                            sequence += 1
                    
                    # Ensure parent directory exists
                    target_path.parent.mkdir(parents=True, exist_ok=True)
                    
                    # Extract the file
                    try:
                        with zip_ref.open(member_name) as source:
                            with open(target_path, 'wb') as target:
                                target.write(source.read())
                        extracted_count += 1
                    except Exception as e:
                        print(f"Warning: Could not extract {member_name} from {zip_path}: {e}")
                        continue
            
            return extracted_count, extract_dir
            
        except zipfile.BadZipFile:
            print(f"Warning: {zip_path} is not a valid zip file")
            return 0, None
        except Exception as e:
            print(f"Error extracting {zip_path}: {e}")
            return 0, None
    
    def scan(self):
        """Recursively scan the directory tree."""
        print(f"Scanning {self.root_path}...")
        
        for root, dirs, files in os.walk(self.root_path):
            root_path = Path(root)
            
            # Process junk directories and their contents before removing them from dirs list
            junk_dirs_found = []
            for d in dirs[:]:
                dir_path = root_path / d
                if self.is_junk_dir(dir_path):
                    junk_dirs_found.append(str(dir_path.relative_to(self.root_path)))
                    # Scan contents of junk directory before removing it
                    self._scan_junk_directory(dir_path)
                    dirs.remove(d)
            
            if junk_dirs_found:
                self.stats['junk_dirs'].extend(junk_dirs_found)
            
            # Process files
            for file in files:
                file_path = root_path / file
                
                # Skip utility's own files in root directory
                if root_path == self.root_path and file in UTILITY_FILES:
                    continue
                
                # Extract zip files before processing
                ext = file_path.suffix.lower() if file_path.suffix else 'no-ext'
                if ext == '.zip':
                    print(f"Extracting {file_path.relative_to(self.root_path)}...")
                    extracted, extract_dir = self.extract_zip_file(file_path)
                    if extracted > 0 and extract_dir:
                        print(f"  Extracted {extracted} file(s) to {extract_dir.relative_to(self.root_path)}")
                        # Add the extraction directory to dirs list so it gets processed
                        extract_dir_name = extract_dir.name
                        if extract_dir_name not in dirs and extract_dir.parent == root_path:
                            dirs.append(extract_dir_name)
                
                try:
                    size = file_path.stat().st_size
                    
                    # Update stats
                    self.stats['total_files'] += 1
                    self.stats['total_size'] += size
                    self.stats['file_types'][ext]['count'] += 1
                    self.stats['file_types'][ext]['size'] += size
                    
                    # Check if junk
                    is_junk, reason = self.is_junk_file(file_path)
                    if is_junk:
                        self.stats['junk_files'].append({
                            'path': str(file_path.relative_to(self.root_path)),
                            'size': size,
                            'reason': reason
                        })
                    
                    # Check if media
                    if self.is_media_file(file_path):
                        self.stats['media_files'] += 1
                        self.stats['media_size'] += size
                    
                    # Build directory tree
                    rel_path = file_path.relative_to(self.root_path)
                    parts = rel_path.parts
                    
                    # Navigate to the parent directory node
                    # Structure: each dir is {'files': [], 'subdirs': {subdir_name: {...}}}
                    current = self.directory_tree
                    for part in parts[:-1]:  # All but the filename
                        if part not in current:
                            current[part] = {'files': [], 'subdirs': {}}
                        # Ensure structure is correct
                        if 'files' not in current[part]:
                            current[part]['files'] = []
                        if 'subdirs' not in current[part]:
                            current[part]['subdirs'] = {}
                        # Move into this directory's subdirs for next level
                        current = current[part]['subdirs']
                    
                    # Now find the actual parent directory node (not subdirs) to add file
                    if len(parts) == 1:
                        # Root level file
                        if 'files' not in self.directory_tree:
                            self.directory_tree['files'] = []
                        self.directory_tree['files'].append({
                            'name': parts[-1],
                            'size': size,
                            'ext': ext,
                            'is_junk': is_junk,
                            'is_media': self.is_media_file(file_path),
                            'reason': reason if is_junk else None
                        })
                    else:
                        # Navigate to parent directory node
                        parent_node = self.directory_tree
                        for part in parts[:-1]:
                            if part not in parent_node:
                                parent_node[part] = {'files': [], 'subdirs': {}}
                            parent_node = parent_node[part]
                        
                        # Add file to parent directory's files list
                        if 'files' not in parent_node:
                            parent_node['files'] = []
                        
                        parent_node['files'].append({
                            'name': parts[-1],
                            'size': size,
                            'ext': ext,
                            'is_junk': is_junk,
                            'is_media': self.is_media_file(file_path),
                            'reason': reason if is_junk else None
                        })
                    
                except (OSError, PermissionError) as e:
                    print(f"Error accessing {file_path}: {e}")
            
            self.stats['total_dirs'] += 1
        
        print(f"Scan complete: {self.stats['total_files']} files, {self.stats['total_dirs']} directories")
        print(f"Found {len(self.stats['junk_files'])} junk files")
        print(f"Found {len(self.stats['junk_dirs'])} junk directories")
    
    def generate_html(self, output_path='index.html'):
        """Generate an HTML index file."""
        print(f"Generating {output_path}...")
        
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Photo/Video Library Index</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: #f5f5f5;
            color: #333;
            line-height: 1.6;
        }}
        
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }}
        
        header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }}
        
        h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
        }}
        
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        
        .stat-card {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        
        .stat-card h3 {{
            color: #667eea;
            font-size: 0.9em;
            text-transform: uppercase;
            margin-bottom: 10px;
        }}
        
        .stat-card .value {{
            font-size: 2em;
            font-weight: bold;
            color: #333;
        }}
        
        .tabs {{
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
            border-bottom: 2px solid #ddd;
        }}
        
        .tab {{
            padding: 12px 24px;
            background: none;
            border: none;
            cursor: pointer;
            font-size: 1em;
            color: #666;
            border-bottom: 3px solid transparent;
            transition: all 0.3s;
        }}
        
        .tab:hover {{
            color: #667eea;
        }}
        
        .tab.active {{
            color: #667eea;
            border-bottom-color: #667eea;
            font-weight: bold;
        }}
        
        .tab-content {{
            display: none;
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        
        .tab-content.active {{
            display: block;
        }}
        
        .file-type-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }}
        
        .file-type-table th,
        .file-type-table td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #eee;
        }}
        
        .file-type-table th {{
            background: #f8f9fa;
            font-weight: 600;
            color: #667eea;
            cursor: pointer;
            user-select: none;
            position: relative;
            padding-right: 25px;
        }}
        
        .file-type-table th:hover {{
            background: #e9ecef;
        }}
        
        .file-type-table th.sortable::after {{
            content: ' ↕';
            position: absolute;
            right: 8px;
            opacity: 0.5;
        }}
        
        .file-type-table th.sort-asc::after {{
            content: ' ↑';
            opacity: 1;
        }}
        
        .file-type-table th.sort-desc::after {{
            content: ' ↓';
            opacity: 1;
        }}
        
        .file-type-table tr:hover {{
            background: #f8f9fa;
        }}
        
        .file-type-table tr.junk-row {{
            background-color: #ffe6e6;
        }}
        
        .file-type-table tr.junk-row:hover {{
            background-color: #ffcccc;
        }}
        
        .junk-file {{
            color: #dc3545;
            font-weight: 500;
        }}
        
        .media-file {{
            color: #28a745;
        }}
        
        .directory-tree {{
            font-family: 'Courier New', monospace;
            font-size: 0.9em;
        }}
        
        .dir-item {{
            margin: 5px 0;
            padding: 5px;
            cursor: pointer;
        }}
        
        .dir-item:hover {{
            background: #f0f0f0;
        }}
        
        .dir-item.expanded .dir-name::before {{
            content: '▼ ';
        }}
        
        .dir-item.collapsed .dir-name::before {{
            content: '▶ ';
        }}
        
        .dir-children {{
            margin-left: 20px;
            display: none;
        }}
        
        .dir-item.expanded .dir-children {{
            display: block;
        }}
        
        .file-item {{
            margin-left: 20px;
            padding: 3px 0;
            color: #666;
        }}
        
        .file-item.junk {{
            color: #dc3545;
        }}
        
        .file-item.media {{
            color: #28a745;
        }}
        
        .search-box {{
            width: 100%;
            padding: 12px;
            font-size: 1em;
            border: 2px solid #ddd;
            border-radius: 6px;
            margin-bottom: 20px;
        }}
        
        .search-box:focus {{
            outline: none;
            border-color: #667eea;
        }}
        
        .format-size {{
            font-size: 0.9em;
            color: #666;
        }}
        
        .junk-summary {{
            background: #fff3cd;
            border: 1px solid #ffc107;
            padding: 15px;
            border-radius: 6px;
            margin-bottom: 20px;
        }}
        
        .junk-summary h3 {{
            color: #856404;
            margin-bottom: 10px;
        }}
        
        .junk-list {{
            max-height: 400px;
            overflow-y: auto;
        }}
        
        .junk-item {{
            padding: 8px;
            border-bottom: 1px solid #eee;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        
        .junk-item:hover {{
            background: #f8f9fa;
        }}
        
        .delete-btn {{
            background: #dc3545;
            color: white;
            border: none;
            padding: 6px 12px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 0.85em;
        }}
        
        .delete-btn:hover {{
            background: #c82333;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>📸 Photo/Video Library Index</h1>
            <p>Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            <p>Root: {escape(str(self.root_path))}</p>
        </header>
        
        <div class="stats-grid">
            <div class="stat-card">
                <h3>Total Files</h3>
                <div class="value">{self.stats['total_files']:,}</div>
            </div>
            <div class="stat-card">
                <h3>Total Size</h3>
                <div class="value">{self._format_size(self.stats['total_size'])}</div>
            </div>
            <div class="stat-card">
                <h3>Media Files</h3>
                <div class="value">{self.stats['media_files']:,}</div>
            </div>
            <div class="stat-card">
                <h3>Junk Files</h3>
                <div class="value" style="color: #dc3545;">{len(self.stats['junk_files']):,}</div>
            </div>
            <div class="stat-card">
                <h3>Junk Size</h3>
                <div class="value" style="color: #dc3545;">{self._format_size(sum(f['size'] for f in self.stats['junk_files']))}</div>
            </div>
            <div class="stat-card">
                <h3>Directories</h3>
                <div class="value">{self.stats['total_dirs']:,}</div>
            </div>
        </div>
        
        <div class="tabs">
            <button class="tab active" onclick="showTab('file-types')">File Types</button>
            <button class="tab" onclick="showTab('junk-files')">Junk Files</button>
            <button class="tab" onclick="showTab('directory-tree')">Directory Tree</button>
        </div>
        
        <div id="file-types" class="tab-content active">
            <h2>File Types Statistics</h2>
            <input type="text" class="search-box" id="file-type-search" placeholder="Search file types..." onkeyup="filterFileTypes()">
            <table class="file-type-table">
                <thead>
                    <tr>
                        <th class="sortable" onclick="sortTable(0, 'text')">Extension</th>
                        <th class="sortable" onclick="sortTable(1, 'number')">Count</th>
                        <th class="sortable" onclick="sortTable(2, 'number')">Total Size</th>
                        <th class="sortable" onclick="sortTable(3, 'number')">Average Size</th>
                        <th class="sortable" onclick="sortTable(4, 'text')">Type</th>
                    </tr>
                </thead>
                <tbody id="file-type-tbody">
                    {self._generate_file_types_table()}
                </tbody>
            </table>
        </div>
        
        <div id="junk-files" class="tab-content">
            <h2>Junk Files</h2>
            <div class="junk-summary">
                <h3>⚠️ Found {len(self.stats['junk_files'])} junk files</h3>
                <p>Total junk size: {self._format_size(sum(f['size'] for f in self.stats['junk_files']))}</p>
                <p><strong>Note:</strong> Review files carefully before deleting. Use the Python script to delete junk files.</p>
            </div>
            <input type="text" class="search-box" id="junk-search" placeholder="Search junk files..." onkeyup="filterJunkFiles()">
            <div class="junk-list">
                {self._generate_junk_files_list()}
            </div>
        </div>
        
        <div id="directory-tree" class="tab-content">
            <h2>Directory Tree</h2>
            <input type="text" class="search-box" id="tree-search" placeholder="Search directories..." onkeyup="filterTree()">
            <div class="directory-tree" id="directory-tree-content">
                {self._generate_directory_tree()}
            </div>
        </div>
    </div>
    
    <script>
        function showTab(tabName) {{
            // Hide all tabs
            document.querySelectorAll('.tab-content').forEach(tab => {{
                tab.classList.remove('active');
            }});
            document.querySelectorAll('.tab').forEach(btn => {{
                btn.classList.remove('active');
            }});
            
            // Show selected tab
            document.getElementById(tabName).classList.add('active');
            event.target.classList.add('active');
        }}
        
        function toggleDir(element) {{
            element.classList.toggle('expanded');
            element.classList.toggle('collapsed');
        }}
        
        function filterFileTypes() {{
            const input = document.getElementById('file-type-search');
            const filter = input.value.toLowerCase();
            const rows = document.querySelectorAll('#file-type-tbody tr');
            
            rows.forEach(row => {{
                const text = row.textContent.toLowerCase();
                row.style.display = text.includes(filter) ? '' : 'none';
            }});
        }}
        
        function filterJunkFiles() {{
            const input = document.getElementById('junk-search');
            const filter = input.value.toLowerCase();
            const items = document.querySelectorAll('.junk-item');
            
            items.forEach(item => {{
                const text = item.textContent.toLowerCase();
                item.style.display = text.includes(filter) ? '' : 'none';
            }});
        }}
        
        function filterTree() {{
            const input = document.getElementById('tree-search');
            const filter = input.value.toLowerCase();
            const items = document.querySelectorAll('.dir-item, .file-item');
            
            items.forEach(item => {{
                const text = item.textContent.toLowerCase();
                item.style.display = text.includes(filter) ? '' : 'none';
            }});
        }}
        
        let currentSort = {{ column: 1, direction: 'desc' }};
        
        function sortTable(columnIndex, type) {{
            const table = document.getElementById('file-type-tbody');
            const rows = Array.from(table.querySelectorAll('tr'));
            const headers = document.querySelectorAll('.file-type-table th');
            
            // Remove sort classes from all headers
            headers.forEach(h => {{
                h.classList.remove('sort-asc', 'sort-desc');
            }});
            
            // Determine sort direction
            let direction = 'asc';
            if (currentSort.column === columnIndex && currentSort.direction === 'asc') {{
                direction = 'desc';
            }}
            
            // Add sort class to current header
            headers[columnIndex].classList.add(direction === 'asc' ? 'sort-asc' : 'sort-desc');
            
            // Sort rows
            rows.sort((a, b) => {{
                const aCell = a.cells[columnIndex];
                const bCell = b.cells[columnIndex];
                let aValue, bValue;
                
                if (type === 'number') {{
                    // Use data attributes for accurate numeric sorting
                    if (columnIndex === 1) {{
                        // Count column
                        aValue = parseFloat(a.dataset.count) || 0;
                        bValue = parseFloat(b.dataset.count) || 0;
                    }} else if (columnIndex === 2) {{
                        // Total Size column
                        aValue = parseFloat(a.dataset.size) || 0;
                        bValue = parseFloat(b.dataset.size) || 0;
                    }} else if (columnIndex === 3) {{
                        // Average Size column
                        aValue = parseFloat(a.dataset.avgSize) || 0;
                        bValue = parseFloat(b.dataset.avgSize) || 0;
                    }} else {{
                        // Fallback to parsing text
                        const aText = aCell.textContent.trim();
                        const bText = bCell.textContent.trim();
                        aValue = parseFloat(aText.replace(/,/g, '')) || parseSize(aText);
                        bValue = parseFloat(bText.replace(/,/g, '')) || parseSize(bText);
                    }}
                }} else {{
                    aValue = aCell.textContent.trim().toLowerCase();
                    bValue = bCell.textContent.trim().toLowerCase();
                }}
                
                if (direction === 'asc') {{
                    return aValue > bValue ? 1 : aValue < bValue ? -1 : 0;
                }} else {{
                    return aValue < bValue ? 1 : aValue > bValue ? -1 : 0;
                }}
            }});
            
            // Re-append sorted rows
            rows.forEach(row => table.appendChild(row));
            
            currentSort = {{ column: columnIndex, direction: direction }};
        }}
        
        function parseSize(sizeStr) {{
            const units = {{ 'B': 1, 'KB': 1024, 'MB': 1024*1024, 'GB': 1024*1024*1024, 'TB': 1024*1024*1024*1024 }};
            const match = sizeStr.match(/([\\d.]+)\\s*([A-Z]+)/);
            if (match) {{
                const value = parseFloat(match[1]);
                const unit = match[2].toUpperCase();
                return value * (units[unit] || 1);
            }}
            return 0;
        }}
        
        // Initialize table with default sort (by count, descending)
        document.addEventListener('DOMContentLoaded', function() {{
            sortTable(1, 'number');
        }});
    </script>
</body>
</html>"""
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)
        
        print(f"HTML index generated: {output_path}")
    
    def _format_size(self, size):
        """Format file size in human-readable format."""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.2f} {unit}"
            size /= 1024.0
        return f"{size:.2f} PB"
    
    def _generate_file_types_table(self):
        """Generate HTML table for file types."""
        rows = []
        sorted_types = sorted(
            self.stats['file_types'].items(),
            key=lambda x: x[1]['count'],
            reverse=True
        )
        
        for ext, data in sorted_types:
            avg_size = data['size'] / data['count'] if data['count'] > 0 else 0
            ext_lower = ext.lower() if ext else ''
            
            # Check if it's a media file (image or video)
            is_media = ext_lower in MEDIA_EXTENSIONS
            is_junk = not is_media
            
            file_type = 'Media' if is_media else 'Junk'
            
            row_class = ' class="junk-row"' if is_junk else ''
            rows.append(f"""
                <tr{row_class} data-count="{data['count']}" data-size="{data['size']}" data-avg-size="{avg_size}">
                    <td><strong>{escape(ext if ext else 'no-ext')}</strong></td>
                    <td>{data['count']:,}</td>
                    <td>{self._format_size(data['size'])}</td>
                    <td>{self._format_size(avg_size)}</td>
                    <td>{file_type}</td>
                </tr>
            """)
        
        return ''.join(rows)
    
    def _generate_junk_files_list(self):
        """Generate HTML list for junk files."""
        if not self.stats['junk_files']:
            return '<p>No junk files found.</p>'
        
        items = []
        for junk in sorted(self.stats['junk_files'], key=lambda x: x['size'], reverse=True):
            items.append(f"""
                <div class="junk-item">
                    <div>
                        <strong>{escape(junk['path'])}</strong><br>
                        <span class="format-size">{self._format_size(junk['size'])} • {escape(junk['reason'])}</span>
                    </div>
                </div>
            """)
        
        return ''.join(items)
    
    def _generate_directory_tree(self):
        """Generate HTML directory tree."""
        def build_tree_html(tree, path='', level=0):
            html_parts = []
            
            # Get directories (keys that are dicts with 'files' and 'subdirs')
            dirs = []
            files = []
            
            for key, value in tree.items():
                if isinstance(value, dict):
                    if 'files' in value or 'subdirs' in value:
                        dirs.append(key)
                    # Check if it's actually a file list (shouldn't happen, but be safe)
                    elif isinstance(value, list):
                        files.extend(value)
                elif key == 'files' and isinstance(value, list):
                    files = value
            
            # Sort directories and files
            dirs = sorted(dirs)
            files = sorted(files, key=lambda x: x['name'] if isinstance(x, dict) else str(x))
            
            # Process directories
            for dir_name in dirs:
                dir_path = f"{path}/{dir_name}" if path else dir_name
                dir_node = tree[dir_name]
                html_parts.append(f'<div class="dir-item collapsed" onclick="toggleDir(this)">')
                html_parts.append(f'<span class="dir-name">{escape(dir_name)}/</span>')
                html_parts.append('<div class="dir-children">')
                
                # Add files in this directory first
                if 'files' in dir_node:
                    for file_info in sorted(dir_node['files'], key=lambda x: x['name']):
                        classes = []
                        if file_info['is_junk']:
                            classes.append('junk')
                        if file_info['is_media']:
                            classes.append('media')
                        class_str = ' '.join(classes)
                        html_parts.append(f'<div class="file-item {class_str}">{escape(file_info["name"])} <span class="format-size">({self._format_size(file_info["size"])})</span></div>')
                
                # Recursively add subdirectories
                if 'subdirs' in dir_node:
                    html_parts.append(build_tree_html(dir_node['subdirs'], dir_path, level + 1))
                
                html_parts.append('</div></div>')
            
            # Add root-level files (if any)
            if level == 0 and files:
                for file_info in files:
                    if isinstance(file_info, dict):
                        classes = []
                        if file_info.get('is_junk'):
                            classes.append('junk')
                        if file_info.get('is_media'):
                            classes.append('media')
                        class_str = ' '.join(classes)
                        html_parts.append(f'<div class="file-item {class_str}">{escape(file_info["name"])} <span class="format-size">({self._format_size(file_info["size"])})</span></div>')
            
            return ''.join(html_parts)
        
        return build_tree_html(self.directory_tree)
    
    def save_stats_json(self, output_path='library_stats.json'):
        """Save statistics to JSON file."""
        stats_dict = {
            'scan_date': datetime.now().isoformat(),
            'root_path': str(self.root_path),
            'stats': {
                'total_files': self.stats['total_files'],
                'total_dirs': self.stats['total_dirs'],
                'total_size': self.stats['total_size'],
                'media_files': self.stats['media_files'],
                'media_size': self.stats['media_size'],
                'junk_files_count': len(self.stats['junk_files']),
                'junk_dirs_count': len(self.stats['junk_dirs']),
            },
            'file_types': dict(self.stats['file_types']),
            'junk_files': self.stats['junk_files'][:1000],  # Limit to first 1000
            'junk_dirs': self.stats['junk_dirs']
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(stats_dict, f, indent=2)
        
        print(f"Statistics saved to {output_path}")
    
    def delete_junk_files(self, dry_run=True):
        """Delete junk files. Set dry_run=False to actually delete."""
        if dry_run:
            print("\n=== DRY RUN MODE - No files will be deleted ===")
        else:
            print("\n=== DELETION MODE - Files will be permanently deleted ===")
            response = input("Are you sure you want to delete junk files? (yes/no): ")
            if response.lower() != 'yes':
                print("Deletion cancelled.")
                return
        
        deleted_count = 0
        deleted_size = 0
        errors = []
        
        # Delete junk files
        for junk in self.stats['junk_files']:
            file_path = self.root_path / junk['path']
            try:
                if file_path.exists():
                    if not dry_run:
                        file_path.unlink()
                    deleted_count += 1
                    deleted_size += junk['size']
                    print(f"{'Would delete' if dry_run else 'Deleted'}: {junk['path']}")
            except Exception as e:
                errors.append(f"Error deleting {junk['path']}: {e}")
        
        # Delete junk directories
        for junk_dir in self.stats['junk_dirs']:
            dir_path = self.root_path / junk_dir
            try:
                if dir_path.exists() and dir_path.is_dir():
                    if not dry_run:
                        import shutil
                        shutil.rmtree(dir_path)
                    print(f"{'Would delete' if dry_run else 'Deleted'} directory: {junk_dir}")
            except Exception as e:
                errors.append(f"Error deleting directory {junk_dir}: {e}")
        
        print(f"\n{'Would delete' if dry_run else 'Deleted'}: {deleted_count} files, {self._format_size(deleted_size)}")
        if errors:
            print(f"\nErrors: {len(errors)}")
            for error in errors[:10]:
                print(f"  {error}")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Photo/Video Library Manager')
    parser.add_argument('--root', type=str, default='.', help='Root directory to scan (default: current directory)')
    parser.add_argument('--html', type=str, default='index.html', help='Output HTML file (default: index.html)')
    parser.add_argument('--json', type=str, default='library_stats.json', help='Output JSON stats file')
    parser.add_argument('--delete', action='store_true', help='Delete junk files (default: dry run)')
    parser.add_argument('--dry-run', action='store_true', default=True, help='Dry run mode (default: True)')
    
    args = parser.parse_args()
    
    scanner = LibraryScanner(args.root)
    scanner.scan()
    scanner.generate_html(args.html)
    scanner.save_stats_json(args.json)
    
    if args.delete:
        scanner.delete_junk_files(dry_run=not args.delete)
    else:
        print("\nTo delete junk files, run with --delete flag")
        print("Example: python synonara.py --delete")


if __name__ == '__main__':
    main()

