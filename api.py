from flask import Flask, request, jsonify, send_file, Response
from flask_cors import CORS
from pytubefix import YouTube, Playlist, Search
import os
import threading
import uuid
import io

app = Flask(__name__)
CORS(app)

download_status = {}

def get_download_path():
    path = 'api_downloads'
    os.makedirs(path, exist_ok=True)
    return path


@app.route('/')
def home():
    """API Home Page"""
    return jsonify({
        'message': 'YouTube Downloader API - by knowlay',
        'version': '1.0',
        'endpoints': {
            'GET /api/info?url=VIDEO_URL': 'Get video information',
            'GET /api/download?url=VIDEO_URL&quality=highest': 'Download video directly',
            'GET /api/audio?url=VIDEO_URL': 'Download audio directly',
            'GET /api/thumbnail?url=VIDEO_URL': 'Get thumbnail',
            'GET /api/search?q=QUERY': 'Search videos',
            'GET /api/playlist?url=PLAYLIST_URL': 'Get playlist info'
        }
    })


@app.route('/api/info', methods=['GET'])
def get_video_info_url():
    """Get video info using URL parameter"""
    try:
        url = request.args.get('url')
        
        if not url:
            return jsonify({'error': 'URL parameter is required'}), 400
        
        yt = YouTube(url)
        
        progressive_streams = []
        for stream in yt.streams.filter(progressive=True, file_extension='mp4').order_by('resolution').desc():
            progressive_streams.append({
                'itag': stream.itag,
                'resolution': stream.resolution,
                'fps': stream.fps,
                'filesize_mb': round(stream.filesize / (1024*1024), 2),
                'type': 'progressive'
            })
        
        adaptive_streams = []
        for stream in yt.streams.filter(adaptive=True, type='video', file_extension='mp4').order_by('resolution').desc():
            adaptive_streams.append({
                'itag': stream.itag,
                'resolution': stream.resolution,
                'fps': stream.fps,
                'filesize_mb': round(stream.filesize / (1024*1024), 2),
                'type': 'adaptive'
            })
        
        audio_streams = []
        for stream in yt.streams.filter(only_audio=True):
            audio_streams.append({
                'itag': stream.itag,
                'abr': stream.abr,
                'filesize_mb': round(stream.filesize / (1024*1024), 2)
            })
        
        return jsonify({
            'success': True,
            'video': {
                'title': yt.title,
                'author': yt.author,
                'duration': yt.length,
                'views': yt.views,
                'publish_date': str(yt.publish_date),
                'thumbnail_url': yt.thumbnail_url,
                'description': yt.description[:500]
            },
            'streams': {
                'progressive': progressive_streams,
                'adaptive': adaptive_streams,
                'audio': audio_streams
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/download', methods=['GET'])
def download_video_url():
    """Download video directly using URL parameter"""
    try:
        url = request.args.get('url')
        quality = request.args.get('quality', 'highest')
        itag = request.args.get('itag')
        
        if not url:
            return jsonify({'error': 'URL parameter is required'}), 400
        
        yt = YouTube(url)
        
        if itag:
            stream = yt.streams.get_by_itag(int(itag))
        elif quality == 'highest':
            stream = yt.streams.get_highest_resolution()
        elif quality == 'lowest':
            stream = yt.streams.get_lowest_resolution()
        else:
            stream = yt.streams.filter(res=quality).first()
        
        if not stream:
            return jsonify({'error': 'No stream found for specified quality'}), 404
        
        # Download to memory buffer
        buffer = io.BytesIO()
        stream.stream_to_buffer(buffer)
        buffer.seek(0)
        
        filename = f"{yt.title}.{stream.subtype}"
        
        return send_file(
            buffer,
            as_attachment=True,
            download_name=filename,
            mimetype=stream.mime_type
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/audio', methods=['GET'])
def download_audio_url():
    """Download audio directly using URL parameter"""
    try:
        url = request.args.get('url')
        
        if not url:
            return jsonify({'error': 'URL parameter is required'}), 400
        
        yt = YouTube(url)
        audio_stream = yt.streams.filter(only_audio=True).order_by('abr').desc().first()
        
        if not audio_stream:
            return jsonify({'error': 'No audio stream found'}), 404
        
        buffer = io.BytesIO()
        audio_stream.stream_to_buffer(buffer)
        buffer.seek(0)
        
        filename = f"{yt.title}.{audio_stream.subtype}"
        
        return send_file(
            buffer,
            as_attachment=True,
            download_name=filename,
            mimetype=audio_stream.mime_type
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/thumbnail', methods=['GET'])
def get_thumbnail_url():
    """Get thumbnail URL"""
    try:
        url = request.args.get('url')
        
        if not url:
            return jsonify({'error': 'URL parameter is required'}), 400
        
        yt = YouTube(url)
        
        return jsonify({
            'success': True,
            'title': yt.title,
            'thumbnail_url': yt.thumbnail_url
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/search', methods=['GET'])
def search_videos_url():
    """Search videos using query parameter"""
    try:
        query = request.args.get('q')
        limit = int(request.args.get('limit', 10))
        
        if not query:
            return jsonify({'error': 'Query parameter (q) is required'}), 400
        
        results = Search(query)
        videos = []
        
        for video in results.videos[:limit]:
            videos.append({
                'title': video.title,
                'url': video.watch_url,
                'author': video.author,
                'duration': video.length,
                'views': video.views,
                'thumbnail_url': video.thumbnail_url
            })
        
        return jsonify({
            'success': True,
            'query': query,
            'count': len(videos),
            'results': videos
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/playlist', methods=['GET'])
def get_playlist_info_url():
    """Get playlist info using URL parameter"""
    try:
        url = request.args.get('url')
        limit = int(request.args.get('limit', 20))
        
        if not url:
            return jsonify({'error': 'URL parameter is required'}), 400
        
        playlist = Playlist(url)
        
        videos = []
        for video in playlist.videos[:limit]:
            videos.append({
                'title': video.title,
                'url': video.watch_url,
                'duration': video.length,
                'views': video.views
            })
        
        return jsonify({
            'success': True,
            'playlist': {
                'title': playlist.title,
                'owner': playlist.owner,
                'video_count': len(playlist.videos),
                'videos': videos
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    print("=" * 70)
    print("YouTube Downloader API - Developed by knowlay")
    print("=" * 70)
    print("\nAPI Examples:")
    print("  Video Info:    http://localhost:5000/api/info?url=YOUTUBE_URL")
    print("  Download:      http://localhost:5000/api/download?url=YOUTUBE_URL")
    print("  Audio:         http://localhost:5000/api/audio?url=YOUTUBE_URL")
    print("  Thumbnail:     http://localhost:5000/api/thumbnail?url=YOUTUBE_URL")
    print("  Search:        http://localhost:5000/api/search?q=QUERY")
    print("  Playlist:      http://localhost:5000/api/playlist?url=PLAYLIST_URL")
    print("=" * 70)
    
    app.run(debug=True, host='0.0.0.0', port=5000)
