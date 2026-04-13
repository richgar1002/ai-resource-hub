#!/usr/bin/env python3
"""
AI Resource Hub API Server
Serves all AI infrastructure resources via REST API
"""

import sqlite3
import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import datetime

DB_PATH = "/tmp/ai-resource-hub/hub.db"
PORT = 8400

def get_db():
    return sqlite3.connect(DB_PATH)

def dict_from_row(cursor, row):
    return dict(zip([desc[0] for desc in cursor.description], row))

class AIResourceHubAPI(BaseHTTPRequestHandler):
    
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        
        if path == '/api/stats':
            self.handle_stats()
        elif path == '/api/categories':
            self.handle_categories()
        elif path == '/api/resources':
            self.handle_resources(query)
        elif path.startswith('/api/resources/'):
            rid = path.split('/')[-1]
            if rid.isdigit():
                self.handle_resource(int(rid))
            else:
                self.send_error(400, "Invalid resource ID")
        elif path == '/api/search':
            self.handle_search(query)
        elif path == '/api/benchmarks':
            self.handle_benchmarks(query)
        elif path == '/api/top':
            self.handle_top(query)
        elif path == '/api/compare':
            self.handle_compare(query)
        elif path == '/api/reviews':
            self.handle_reviews(query)
        elif path.startswith('/api/reviews/'):
            rid = path.split('/')[-1]
            if rid.isdigit():
                self.handle_reviews_for_resource(int(rid))
            else:
                self.send_error(400, "Invalid resource ID")
        elif path == '/health':
            self.send_json({"status": "ok", "timestamp": datetime.now().isoformat()})
        else:
            self.send_json({"error": "Not found", "path": path}, status=404)
    
    def do_POST(self):
        parsed = urlparse(self.path)
        
        if parsed.path == '/api/resources':
            self.handle_submit()
        elif parsed.path == '/api/reviews':
            self.handle_submit_review()
        else:
            self.send_error(404, "Not found")
    
    def handle_stats(self):
        conn = get_db()
        
        total = conn.execute("SELECT COUNT(*) FROM resources WHERE is_active = 1").fetchone()[0]
        verified = conn.execute("SELECT COUNT(*) FROM resources WHERE is_verified = 1 AND is_active = 1").fetchone()[0]
        featured = conn.execute("SELECT COUNT(*) FROM resources WHERE is_featured = 1 AND is_active = 1").fetchone()[0]
        
        by_category = conn.execute("""
            SELECT category, COUNT(*) as count 
            FROM resources WHERE is_active = 1 
            GROUP BY category ORDER BY count DESC
        """).fetchall()
        
        by_pricing = conn.execute("""
            SELECT pricing_model, COUNT(*) as count 
            FROM resources WHERE is_active = 1 AND pricing_model IS NOT NULL
            GROUP BY pricing_model
        """).fetchall()
        
        conn.close()
        
        self.send_json({
            "total_resources": total,
            "verified": verified,
            "featured": featured,
            "by_category": dict(by_category),
            "by_pricing": dict(by_pricing)
        })
    
    def handle_categories(self):
        conn = get_db()
        
        cursor = conn.execute("""
            SELECT c.*, COUNT(r.id) as resource_count
            FROM categories c
            LEFT JOIN resources r ON r.category = c.slug AND r.is_active = 1
            WHERE c.is_active = 1
            GROUP BY c.id
            ORDER BY c.display_order
        """)
        
        categories = [dict_from_row(cursor, row) for row in cursor.fetchall()]
        conn.close()
        
        self.send_json({"categories": categories})
    
    def handle_resources(self, query):
        conn = get_db()
        
        limit = min(int(query.get('limit', [20])[0]), 100)
        offset = int(query.get('offset', [0])[0])
        category = query.get('category', [None])[0]
        pricing = query.get('pricing', [None])[0]
        verified = query.get('verified', [None])[0]
        featured = query.get('featured', [None])[0]
        sort = query.get('sort', ['name'])[0]
        
        sql = "SELECT * FROM resources WHERE is_active = 1"
        params = []
        
        if category:
            sql += " AND category = ?"
            params.append(category)
        if pricing:
            sql += " AND pricing_model = ?"
            params.append(pricing)
        if verified:
            sql += " AND is_verified = ?"
            params.append(1 if verified == 'true' else 0)
        if featured:
            sql += " AND is_featured = ?"
            params.append(1 if featured == 'true' else 0)
        
        if sort == 'name':
            sql += " ORDER BY name ASC"
        elif sort == 'newest':
            sql += " ORDER BY created_at DESC"
        elif sort == 'provider':
            sql += " ORDER BY provider ASC"
        elif sort == 'random':
            sql += " ORDER BY RANDOM()"
        
        sql += " LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        
        cursor = conn.execute(sql, params)
        resources = [dict_from_row(cursor, row) for row in cursor.fetchall()]
        
        total = conn.execute("SELECT COUNT(*) FROM resources WHERE is_active = 1").fetchone()[0]
        
        conn.close()
        
        self.send_json({
            "resources": resources,
            "count": len(resources),
            "total": total,
            "limit": limit,
            "offset": offset
        })
    
    def handle_resource(self, rid):
        conn = get_db()
        
        cursor = conn.execute("SELECT * FROM resources WHERE id = ? AND is_active = 1", (rid,))
        row = cursor.fetchone()
        
        if not row:
            conn.close()
            self.send_error(404, "Resource not found")
            return
        
        resource = dict_from_row(cursor, row)
        
        # Get benchmarks
        benchmarks = conn.execute("""
            SELECT * FROM benchmarks WHERE resource_id = ? ORDER BY benchmark_name
        """, (rid,)).fetchall()
        resource['benchmarks'] = [dict_from_row(conn.execute("SELECT * FROM benchmarks WHERE resource_id = ?", (rid,)).cursor, b) for b in benchmarks]
        
        # Get category info
        cat = conn.execute("SELECT * FROM categories WHERE slug = ?", (resource['category'],)).fetchone()
        if cat:
            resource['category_info'] = dict_from_row(conn.execute("SELECT * FROM categories WHERE slug = ?", (resource['category'],)).cursor, cat)
        
        conn.close()
        
        self.send_json({"resource": resource})
    
    def handle_search(self, query):
        q = query.get('q', [''])[0].lower()
        limit = min(int(query.get('limit', [20])[0]), 100)
        category = query.get('category', [None])[0]
        
        if not q:
            self.send_json({"resources": [], "count": 0})
            return
        
        conn = get_db()
        
        sql = """
            SELECT * FROM resources 
            WHERE is_active = 1 
              AND (LOWER(name) LIKE ? OR LOWER(description) LIKE ? OR LOWER(provider) LIKE ? OR LOWER(tags) LIKE ?)
        """
        params = [f'%{q}%', f'%{q}%', f'%{q}%', f'%{q}%']
        
        if category:
            sql += " AND category = ?"
            params.append(category)
        
        sql += " ORDER BY CASE WHEN LOWER(name) = ? THEN 0 WHEN LOWER(name) LIKE ? THEN 1 ELSE 2 END, name ASC LIMIT ?"
        params.extend([q, f'{q}%', limit])
        
        cursor = conn.execute(sql, params)
        resources = [dict_from_row(cursor, row) for row in cursor.fetchall()]
        
        conn.close()
        
        self.send_json({"query": q, "resources": resources, "count": len(resources)})
    
    def handle_benchmarks(self, query):
        resource_id = query.get('resource_id', [None])[0]
        
        conn = get_db()
        
        if resource_id:
            cursor = conn.execute("""
                SELECT b.*, r.name as resource_name
                FROM benchmarks b
                JOIN resources r ON b.resource_id = r.id
                WHERE b.resource_id = ?
                ORDER BY b.benchmark_name
            """, (int(resource_id),))
        else:
            cursor = conn.execute("""
                SELECT benchmark_name, COUNT(*) as count,
                       AVG(score) as avg_score, MAX(score) as max_score
                FROM benchmarks
                GROUP BY benchmark_name ORDER BY count DESC
            """)
        
        results = [dict_from_row(cursor, row) for row in cursor.fetchall()]
        conn.close()
        
        if resource_id:
            self.send_json({"benchmarks": results})
        else:
            self.send_json({"benchmark_summary": results})
    
    def handle_top(self, query):
        benchmark = query.get('benchmark', ['mmlu'])[0]
        limit = min(int(query.get('limit', [10])[0]), 50)
        
        conn = get_db()
        
        cursor = conn.execute("""
            SELECT b.score, b.benchmark_name, r.id, r.name, r.provider, r.category, r.pricing_model
            FROM benchmarks b
            JOIN resources r ON b.resource_id = r.id
            WHERE b.benchmark_name = ? AND r.is_active = 1
            ORDER BY b.score DESC
            LIMIT ?
        """, (benchmark, limit))
        
        results = [dict_from_row(cursor, row) for row in cursor.fetchall()]
        conn.close()
        
        self.send_json({"benchmark": benchmark, "results": results})
    
    def handle_compare(self, query):
        ids = query.get('id', [])
        if not ids:
            self.send_json({"error": "Need at least 2 resource IDs"}, status=400)
            return
        
        ids = [int(i) for i in ids[:5]]  # Max 5
        if len(ids) < 2:
            self.send_json({"error": "Need at least 2 resource IDs"}, status=400)
            return
        
        conn = get_db()
        
        placeholders = ','.join('?' * len(ids))
        cursor = conn.execute(f"""
            SELECT r.*, b.benchmark_name, b.score
            FROM resources r
            LEFT JOIN benchmarks b ON r.id = b.resource_id
            WHERE r.id IN ({placeholders}) AND r.is_active = 1
            ORDER BY r.name
        """, ids)
        
        resources = {}
        for row in cursor.fetchall():
            r = dict_from_row(cursor, row)
            rid = r['id']
            if rid not in resources:
                resources[rid] = {k: v for k, v in r.items() if k not in ['benchmark_name', 'score']}
                resources[rid]['benchmarks'] = []
            if r['benchmark_name']:
                resources[rid]['benchmarks'].append({
                    'name': r['benchmark_name'],
                    'score': r['score']
                })
        
        conn.close()
        
        self.send_json({"resources": list(resources.values())})
    
    def handle_reviews(self, query):
        """Get reviews, optionally filtered by resource_id"""
        resource_id = query.get('resource_id', [None])[0]
        limit = min(int(query.get('limit', [20])[0]), 50)

        conn = get_db()

        if resource_id:
            cursor = conn.execute("""
                SELECT r.*, res.name as resource_name
                FROM reviews r
                JOIN resources res ON r.resource_id = res.id
                WHERE r.resource_id = ?
                ORDER BY r.helpful_count DESC, r.created_at DESC
                LIMIT ?
            """, (int(resource_id), limit))

            reviews = [dict_from_row(cursor, row) for row in cursor.fetchall()]

            # Get average rating
            avg = conn.execute("""
                SELECT AVG(rating) as avg_rating, COUNT(*) as count
                FROM reviews WHERE resource_id = ?
            """, (int(resource_id),)).fetchone()

            conn.close()

            self.send_json({
                "reviews": reviews,
                "count": len(reviews),
                "avg_rating": round(avg[0], 1) if avg[0] else None,
                "total_reviews": avg[1]
            })
        else:
            # Return all recent reviews
            cursor = conn.execute("""
                SELECT r.*, res.name as resource_name
                FROM reviews r
                JOIN resources res ON r.resource_id = res.id
                ORDER BY r.created_at DESC
                LIMIT ?
            """, (limit,))
            
            reviews = [dict_from_row(cursor, row) for row in cursor.fetchall()]
            conn.close()
            
            self.send_json({"reviews": reviews, "count": len(reviews)})
    
    def handle_reviews_for_resource(self, resource_id):
        """Get reviews for a specific resource"""
        query = parse_qs("")
        query['resource_id'] = [str(resource_id)]
        self.handle_reviews(query)
    
    def handle_submit_review(self):
        """Submit a new review"""
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode()
        
        try:
            data = json.loads(body)
        except:
            self.send_json({"error": "Invalid JSON"}, status=400)
            return
        
        required = ['resource_id', 'rating', 'content']
        missing = [f for f in required if not data.get(f)]
        if missing:
            self.send_json({"error": f"Missing: {missing}"}, status=400)
            return
        
        if not 1 <= data['rating'] <= 5:
            self.send_json({"error": "Rating must be 1-5"}, status=400)
            return
        
        conn = get_db()
        
        try:
            cursor = conn.execute("""
                INSERT INTO reviews (resource_id, reviewer, rating, title, content, pros, cons, use_case, is_verified)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                int(data['resource_id']),
                data.get('reviewer', 'Anonymous'),
                int(data['rating']),
                data.get('title', ''),
                data['content'],
                json.dumps(data.get('pros', [])),
                json.dumps(data.get('cons', [])),
                data.get('use_case', ''),
                0
            ))
            review_id = cursor.lastrowid
            conn.commit()
            
            self.send_json({"success": True, "id": review_id}, status=201)
        except Exception as e:
            self.send_json({"error": str(e)}, status=500)
        finally:
            conn.close()
    
    def handle_submit(self):
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode()
        
        try:
            data = json.loads(body)
        except:
            self.send_json({"error": "Invalid JSON"}, status=400)
            return
        
        required = ['name', 'description', 'category']
        missing = [f for f in required if not data.get(f)]
        if missing:
            self.send_json({"error": f"Missing: {missing}"}, status=400)
            return
        
        conn = get_db()
        
        import re
        slug = re.sub(r'[^a-z0-9]+', '-', data['name'].lower()).strip('-')
        
        try:
            cursor = conn.execute("""
                INSERT INTO resources (name, slug, description, provider, website, github_url,
                    category, pricing_model, pricing_notes, source, confidence)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'manual', ?)
            """, (
                data['name'][:200], slug[:100],
                data['description'], data.get('provider', ''),
                data.get('website', ''), data.get('github_url', ''),
                data['category'], data.get('pricing_model', 'unknown'),
                data.get('pricing_notes', ''),
                data.get('confidence', 'low')
            ))
            rid = cursor.lastrowid
            conn.commit()
            
            self.send_json({"success": True, "id": rid}, status=201)
        except Exception as e:
            self.send_json({"error": str(e)}, status=500)
        finally:
            conn.close()
    
    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data, indent=2).encode())

def run_server():
    server = HTTPServer(('0.0.0.0', PORT), AIResourceHubAPI)
    print(f"AI Resource Hub API running on http://0.0.0.0:{PORT}")
    print("Endpoints:")
    print("  GET  /api/stats        - Hub statistics")
    print("  GET  /api/categories  - All categories")
    print("  GET  /api/resources   - List resources (filter: category, pricing, verified)")
    print("  GET  /api/resources/:id - Single resource")
    print("  GET  /api/search?q=   - Search")
    print("  GET  /api/benchmarks  - Benchmark summary")
    print("  GET  /api/top?benchmark=X - Top by benchmark")
    print("  GET  /api/compare?id=X&id=Y - Compare 2+ resources")
    print("  POST /api/resources  - Submit new resource")
    print("  GET  /health          - Health check")
    server.serve_forever()

if __name__ == "__main__":
    run_server()
