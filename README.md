# Automated Video Highlights & Chapter Indexing AI

**Individual Mini Project — PS P4CODE190**  
**Student:** Muthulakshmi U. · Third Year CSE, Section C  
**Institution:** V.S.B. College of Engineering Technical Campus

A local Flask web application that accepts a video, creates a transcript, groups transcript segments into timestamped chapters, ranks candidate highlight moments, and exports chapter notes, subtitles and highlight clips.

## Features
- Responsive dark dashboard with video upload and transcript fallback.
- Automatic speech recognition using Faster-Whisper (optional).
- Chapter grouping with automatically suggested titles and short summaries.
- Rule-based highlight candidate scoring using cue phrases and segment length.
- Searchable transcript and timestamped chapter/highlight lists.
- Export chapters as Markdown, transcript as SRT, and analysis as JSON.
- Export highlight MP4 clips using FFmpeg.

## Requirements
- Python 3.10 or newer.
- FFmpeg and FFprobe installed and available on PATH for video duration and clip export.
- Internet access is needed only the first time Faster-Whisper downloads its model.

## Run on Windows
1. Install Python 3.10+ and FFmpeg. During FFmpeg setup, add its `bin` folder to PATH.
2. Extract this ZIP and open Command Prompt in the project folder.
3. Create and activate a virtual environment:
   ```bat
   py -m venv .venv
   .venv\Scripts\activate
   ```
4. Install dependencies:
   ```bat
   pip install -r requirements.txt
   ```
5. Start the app:
   ```bat
   python app.py
   ```
6. Open `http://127.0.0.1:5000` in Chrome or Edge.

## Run without installing the speech model
Paste a transcript in the optional transcript box before uploading. The app estimates timestamps proportionally across the video duration. This mode is clearly labelled and should not be presented as frame-accurate or ASR-generated timestamps.

## How the pipeline works
1. **Input:** validate and save the uploaded video.
2. **Media metadata:** FFprobe reads duration.
3. **Speech-to-text:** Faster-Whisper generates timestamped transcript segments, or the user supplies text.
4. **Chapter indexing:** transcript segments are grouped into approximately three-minute sections; frequent meaningful terms suggest chapter titles.
5. **Highlight ranking:** cue words and transcript segment length produce candidate scores; overlapping selections are avoided.
6. **Output:** the dashboard shows chapters, highlights and transcript; FFmpeg can render selected clips.

## Important implementation notes
- The highlight ranker is a transparent baseline, not a trained multimodal model. It currently scores transcript cues and segment length; it does not claim to infer visual importance or emotion.
- In pasted-transcript mode, timestamps are estimates distributed over the video duration. Use Whisper mode for speech-aligned timestamps.
- For a research-grade extension, add visual scene-change features (OpenCV), audio energy/speaker cues, semantic embeddings, and evaluate against annotated datasets such as TVSum and VidChapters-7M.
- Uploaded videos and generated files are stored in `uploads/` and `outputs/`. Do not expose this development server publicly without authentication, upload limits, cleanup policies and security review.

## Project structure
```
automated_video_ai/
├── app.py
├── requirements.txt
├── README.md
├── templates/index.html
├── static/style.css
├── static/app.js
├── uploads/       # runtime uploads (not included in ZIP)
└── outputs/       # runtime analysis and clips (not included in ZIP)
```

## Academic references
- Song et al., **TVSum: Summarizing Web Videos Using Titles**, CVPR 2015.
- Yao et al., **Video Highlight Detection Using Pairwise Deep Ranking**, ICCV 2016.
- **VidChapters-7M: Video Chapters at Scale**, 2023.
- **Chapter-Llama: Efficient Chaptering of Hour-Long Videos**, 2025.

Verify exact bibliographic metadata and cite the original papers in the final report/PPT.
