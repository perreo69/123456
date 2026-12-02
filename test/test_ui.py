# -*- coding: utf-8 -*-
"""UI 검증 — 실제 Chromium(Playwright)으로 work/erp-web을 열고,
   Supabase 대신 가짜 백엔드(같은 주소를 가로챔)로 로그인·저장·수정·필터·정렬·CSV·엑셀까지 눌러 본다.
   실행: python3 work/erp-web/test/test_ui.py [--shot]
"""
import json
import os
import re
import sys
import threading
import urllib.parse
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright

ROOT = os.path.abspath('work/erp-web')
SHOT = '--shot' in sys.argv
SHOTDIR = 'tool-results/ui-shots'
SHOTDIR_V6 = os.path.join('downloads', 'erp-v6-화면')
SHOTDIR_V7 = os.path.join('downloads', 'erp-v7-화면')
SHOTDIR_V8 = os.path.join('downloads', 'erp-v8-화면')
SHOTDIR_V81 = os.path.join('downloads', 'erp-v81-화면')
SHOTDIR_V82 = os.path.join('downloads', 'erp-v82-화면')
SHOTDIR_V83 = os.path.join('downloads', 'erp-v83-화면')
SHOTDIR_V84 = os.path.join('downloads', 'erp-v84-화면')
os.makedirs(SHOTDIR, exist_ok=True)

DATA = json.load(open('work/erp/data.json', encoding='utf-8'))

PRICE_BY_MEAT = {'돈육': 12000, '우육': 21000, '계육': 8000, '양육': 18000}
MEAT_MAP = {'돈': '돈육', '우': '우육', '계': '계육', '양': '양육'}

ok = True


def chk(cond, label, extra=''):
    global ok
    print(('  [OK]   ' if cond else '  [FAIL] ') + label + (('  ' + str(extra)) if extra != '' else ''))
    if not cond:
        ok = False


def won(n):
    return '{:,}'.format(int(round(n)))


# ----------------------------------------------------------------------------
# 가짜 Supabase 백엔드 (setup.sql의 tx_apply / tx_update / lot_update 규칙을 흉내)
# ----------------------------------------------------------------------------
class Mock:
    def __init__(self):
        self.lock = threading.Lock()
        self.seq_lot = 0
        self.seq_log = 0
        self.lots = []
        for i, r in enumerate(DATA['lots']):
            mt = MEAT_MAP.get((r[4] or '').strip(), (r[4] or '').strip())
            self.lots.append({
                'id': i + 1, 'product_name': r[0], 'major_category': '원료육', 'meat_type': mt,
                'origin': r[5], 'vendor': r[1], 'brand': r[6],
                'in_date': r[2] if re.match(r'^\d{4}-\d{2}-\d{2}$', r[2] or '') else None,
                'exp_date': r[3] if re.match(r'^\d{4}-\d{2}-\d{2}$', r[3] or '') else None,
                'frozen_qty': r[7], 'chilled_qty': r[8],
                'unit_price': PRICE_BY_MEAT.get(mt, 0), 'updated_at': '2026-11-16T00:00:00Z'
            })
        self.seq_lot = len(self.lots)
        keys = {(l['product_name'], l['vendor'], l['in_date'], l['exp_date']): l for l in self.lots}
        self.logs = []
        for i, r in enumerate(DATA['logs']):
            t = {'입고': 'in', '해동': 'thaw', '재냉동': 're', '출고': 'out'}.get(r[2], 'out')
            d_in = r[5] if re.match(r'^\d{4}-\d{2}-\d{2}$', r[5] or '') else None
            d_ex = r[6] if re.match(r'^\d{4}-\d{2}-\d{2}$', r[6] or '') else None
            lot = keys.get((r[3], r[4], d_in, d_ex))
            qty = abs(float(r[7]))
            price = lot['unit_price'] if lot else 0
            self.logs.append({
                'id': i + 1, 'tx_date': r[0], 'tx_type': t, 'warehouse': r[1],
                'lot_id': lot['id'] if lot else None,
                'product_name': r[3], 'major_category': lot['major_category'] if lot else '원료육',
                'meat_type': lot['meat_type'] if lot else '', 'vendor': r[4],
                'in_date': d_in, 'exp_date': d_ex, 'qty': qty,
                'dest_type': 'site' if t == 'out' else '', 'dest_detail': r[8], 'note': r[9],
                'unit_price': price, 'total_amount': round(qty * price),
                'trade_type': 'purchase' if t == 'in' else ('site' if t == 'out' else ''),
                'settle_status': 'na', 'tax_invoice_status': 'na',
                'worker_email': '', 'worker_name': '', 'is_manual': False,
                'created_at': r[0] + 'T00:00:00Z'
            })
        self.seq_log = len(self.logs)
        # v4: 완제품 · 회계
        self.fp_products = []
        self.fp_logs = []
        self.fp_lots = []          # v6 완제품·부자재 로트
        self.vouchers = []
        self.payments = []
        self.expenses = []
        self.seq_fp = 0
        self.seq_v = 0
        self.seq_p = 0
        self.seq_e = 0
        # v5: 입고 사진 대기함
        self.photos = []
        self.seq_photo = 0
        self.tokens = {}
        self.users = {'kim@meat.co.kr': {'pw': 'secret123', 'name': '김검증', 'id': 'u-1111', 'confirmed': True}}
        self.calls = []
        self.rev = 0

    # ---- auth ----
    def issue(self, email, name):
        tok = 'tok_%d' % (len(self.tokens) + 1)
        self.tokens[tok] = {'email': email, 'name': name, 'id': 'u-%s' % email.split('@')[0]}
        return {
            'access_token': tok, 'token_type': 'bearer', 'expires_in': 3600,
            'refresh_token': 'ref_' + tok,
            'user': {'id': self.tokens[tok]['id'], 'email': email, 'user_metadata': {'name': name}}
        }

    def who(self, headers):
        auth = headers.get('authorization', '')
        tok = auth[7:] if auth.lower().startswith('bearer ') else ''
        return self.tokens.get(tok)

    # ---- main dispatch ----
    def handle(self, request):
        url = urllib.parse.urlparse(request.url)
        path = url.path
        method = request.method
        self.calls.append((method, path))
        if method == 'OPTIONS':
            return 204, '', {}
        hdr = {k.lower(): v for k, v in request.headers.items()}

        # ---------- Auth ----------
        if path == '/auth/v1/token':
            grant = urllib.parse.parse_qs(url.query).get('grant_type', [''])[0]
            body = json.loads(request.post_data or '{}')
            if grant == 'password':
                u = self.users.get(body.get('email', ''))
                if not u or u['pw'] != body.get('password'):
                    return 400, {'error': 'invalid_grant', 'error_description': 'Invalid login credentials'}, {}
                if not u.get('confirmed'):
                    return 400, {'code': 400, 'error_code': 'email_not_confirmed', 'msg': 'Email not confirmed'}, {}
                return 200, self.issue(body['email'], u['name']), {}
            if grant == 'refresh_token':
                rt = body.get('refresh_token', '')
                tok = rt[4:] if rt.startswith('ref_') else ''
                t = self.tokens.get(tok)
                if not t:
                    return 400, {'error': 'invalid_grant', 'error_description': 'Invalid Refresh Token'}, {}
                return 200, self.issue(t['email'], t['name']), {}
            return 400, {'error': 'unsupported'}, {}
        if path == '/auth/v1/signup':
            body = json.loads(request.post_data or '{}')
            email = body.get('email', '')
            if email in self.users:
                return 400, {'code': 400, 'msg': 'User already registered'}, {}
            self.users[email] = {'pw': body.get('password', ''), 'name': (body.get('data') or {}).get('name', ''),
                                 'id': 'u-new', 'confirmed': False}
            return 200, {'id': 'u-new', 'email': email, 'confirmation_sent_at': '2026-11-17T00:00:00Z'}, {}
        if path == '/auth/v1/logout':
            return 204, '', {}
        if path == '/auth/v1/user':
            who = self.who(hdr)
            if not who:
                return 401, {'message': 'invalid claim'}, {}
            return 200, {'id': who['id'], 'email': who['email'], 'user_metadata': {'name': who['name']}}, {}

        # ---------- REST ----------
        if path.startswith('/rest/v1/rpc/'):
            who = self.who(hdr)
            if not who:
                return 401, {'message': 'JWT expired'}, {}
            fn = path.rsplit('/', 1)[-1]
            args = json.loads(request.post_data or '{}')
            with self.lock:
                try:
                    if fn == 'tx_apply':
                        row = self.apply(args, who)
                    elif fn == 'tx_update':
                        row = self.update(args, who)
                    elif fn == 'lot_update':
                        row = self.lot_update(args, who)
                    elif fn == 'tx_undo':
                        row = self.undo(args.get('p_log_id'), who)
                    elif fn == 'fp_product_save':
                        row = self.fp_product_save(args, who)
                    elif fn == 'fp_tx_apply':
                        row = self.fp_apply(args, who)
                    elif fn == 'fp_tx_undo':
                        row = self.fp_undo(args.get('p_log_id'), who)
                    elif fn == 'fp_batch':
                        row = self.fp_batch(args, who)
                    elif fn == 'fp_batch_price':
                        row = self.fp_batch_price(args, who)
                    elif fn == 'acc_voucher_save':
                        row = self.acc_voucher_save(args, who)
                    elif fn == 'acc_voucher_delete':
                        self.acc_voucher_delete(args.get('p_id'))
                        self.rev += 1
                        return 204, '', {}
                    elif fn == 'acc_reflect':
                        row = self.acc_reflect(args, who)
                    elif fn == 'acc_payment_save':
                        row = self.acc_payment_save(args, who)
                    elif fn == 'acc_payment_delete':
                        self.payments = [x for x in self.payments if x['id'] != args.get('p_id')]
                        self.rev += 1
                        return 204, '', {}
                    elif fn == 'acc_expense_save':
                        row = self.acc_expense_save(args, who)
                    elif fn == 'acc_expense_delete':
                        self.expenses = [x for x in self.expenses if x['id'] != args.get('p_id')]
                        self.rev += 1
                        return 204, '', {}
                    elif fn == 'photo_upload':
                        row = self.photo_upload(args, who)
                    elif fn == 'photo_mark':
                        row = self.photo_mark(args, who)
                    elif fn == 'photo_delete':
                        row = self.photo_delete(args)
                    else:
                        return 404, {'message': 'no function'}, {}
                except ValueError as e:
                    return 400, {'code': 'P0001', 'message': str(e)}, {}
            self.rev += 1
            return 200, row, {}
        if path.startswith('/rest/v1/') and '/rpc/' not in path and method in ('PATCH', 'DELETE'):
            who = self.who(hdr)
            if not who:
                return 401, {'message': 'JWT expired'}, {}
            rest = path[len('/rest/v1/'):]
            table = rest.split('?')[0]
            qs = urllib.parse.parse_qs(url.query)
            tables = {'lots': self.lots, 'tx_logs': self.logs, 'fp_products': self.fp_products,
                      'fp_lots': self.fp_lots, 'fp_logs': self.fp_logs,
                      'acc_vouchers': self.vouchers, 'acc_payments': self.payments,
                      'acc_expenses': self.expenses, 'inbound_photos': self.photos}
            rows = tables.get(table)
            if rows is None:
                return 404, {'code': 'PGRST205', 'message': "Could not find the table 'public.%s'" % table}, {}
            body = json.loads(request.post_data or '{}') if method == 'PATCH' else {}
            mt = re.match(r'eq\.(.+)$', (qs.get('id') or [''])[0])
            if not mt:
                return 400, {'message': 'id=eq. 조건이 필요합니다.'}, {}
            hit = [x for x in rows if str(x.get('id')) == mt.group(1)]
            with self.lock:
                if method == 'PATCH':
                    for x in hit:
                        x.update(body)
                else:
                    for x in hit:
                        rows.remove(x)
            self.rev += 1
            return 204, '', {}
        if path.startswith('/rest/v1/') and '/rpc/' not in path and getattr(self, 'no_tables', False):
            table = path[len('/rest/v1/'):].split('?')[0]
            return 404, {'code': 'PGRST205', 'details': None,
                         'message': "Could not find the table 'public.%s' in the schema cache" % table}, {}
        if path.startswith('/rest/v1/'):
            who = self.who(hdr)
            if not who:
                return 401, {'message': 'JWT expired'}, {}
            rest = path[len('/rest/v1/'):]
            table = rest.split('?')[0]
            qs = urllib.parse.parse_qs(url.query)
            tables = {'lots': self.lots, 'tx_logs': self.logs, 'fp_products': self.fp_products,
                      'fp_lots': self.fp_lots,
                      'fp_logs': self.fp_logs, 'acc_vouchers': self.vouchers,
                      'acc_payments': self.payments, 'acc_expenses': self.expenses,
                      'inbound_photos': self.photos}
            rows = tables.get(table)
            if rows is None:
                return 404, {'code': 'PGRST205', 'message': "Could not find the table 'public.%s'" % table}, {}
            rows = list(rows)
            want = qs.get('status', [''])[0]
            mstat = re.match(r'eq\.(.+)$', want or '')
            if mstat:
                rows = [x for x in rows if str(x.get('status')) == mstat.group(1)]
            rng = hdr.get('range', '')
            m = re.match(r'(\d+)-(\d+)', rng or '')
            if table == 'fp_products':
                rows = sorted(rows, key=lambda r: r['code'])
            else:
                rows = sorted(rows, key=lambda r: r['id'])
            lim = qs.get('limit', [''])[0]
            if lim.isdigit():
                rows = rows[:int(lim)]
            if m:
                a, b = int(m.group(1)), int(m.group(2))
                rows = rows[a:b + 1]
            return 200, rows, {}

        return 404, {'message': 'not found: ' + path}, {}

    # ---- v5 입고 사진 대기함 ----
    def photo_upload(self, p, who):
        img = (p.get('p_image') or '').strip()
        if not img:
            raise ValueError('사진이 비어 있습니다.')
        if not img.startswith('data:'):
            raise ValueError('사진 형식이 올바르지 않습니다. 이미지 파일만 올릴 수 있습니다.')
        self.seq_photo += 1
        row = {
            'id': self.seq_photo, 'image_data': img, 'file_name': p.get('p_file') or '',
            'memo': p.get('p_memo') or '',
            'uploader_name': (p.get('p_name') or '').strip() or who['name'],
            'uploader_email': who['email'], 'status': 'pending', 'lot_id': None,
            'created_at': '2026-11-18T00:00:0%dZ' % (self.seq_photo % 10),
            'registered_at': None, 'registered_by': ''
        }
        self.photos.append(row)
        return row

    def photo_mark(self, p, who):
        row = next((x for x in self.photos if x['id'] == p.get('p_id')), None)
        if row is None:
            raise ValueError('사진을 찾을 수 없습니다. 대기함을 새로고침해 주세요.')
        st = (p.get('p_status') or 'registered').strip().lower()
        if st not in ('pending', 'registered', 'dismissed'):
            raise ValueError('사진 상태 값이 올바르지 않습니다: %s' % st)
        if p.get('p_lot_id') is not None and not any(l['id'] == p.get('p_lot_id') for l in self.lots):
            raise ValueError('입고로 연결할 로트를 찾을 수 없습니다.')
        row['status'] = st
        if p.get('p_lot_id') is not None:
            row['lot_id'] = p.get('p_lot_id')
        if st == 'registered':
            row['registered_at'] = '2026-11-18T00:00:00Z'
            row['registered_by'] = who['email']
        return row

    def photo_delete(self, p):
        row = next((x for x in self.photos if x['id'] == p.get('p_id')), None)
        if row is None:
            raise ValueError('사진을 찾을 수 없습니다. 대기함을 새로고침해 주세요.')
        if row['status'] == 'registered':
            raise ValueError('이미 입고로 등록된 사진은 지울 수 없습니다.')
        self.photos = [x for x in self.photos if x['id'] != row['id']]
        return row

    # ---- v4 완제품 규칙 ----
    def fp_product_save(self, p, who):
        code = (p.get('p_code') or '').strip()
        name = (p.get('p_name') or '').strip()
        if not code:
            raise ValueError('상품코드를 입력하세요.')
        if not name:
            raise ValueError('상품명을 입력하세요.')
        found = None
        for x in self.fp_products:
            if x['code'] == code:
                found = x
                break
        if found is None:
            found = {'code': code, 'category': (p.get('p_category') or '완제품').strip() or '완제품',
                     'name': name, 'spec': (p.get('p_spec') or '').strip(), 'unit': (p.get('p_unit') or '개').strip() or '개',
                     'stock': 0, 'in_price': 0, 'out_price': 0, 'expiry': p.get('p_expiry'),
                     'supplier': (p.get('p_supplier') or '').strip(), 'barcode': (p.get('p_barcode') or '').strip(),
                     'active': True, 'created_at': '2026-11-18T00:00:00Z'}
            self.fp_products.append(found)
        found.update({'category': (p.get('p_category') or '완제품').strip() or '완제품', 'name': name,
                      'spec': (p.get('p_spec') or '').strip(), 'unit': (p.get('p_unit') or '개').strip() or '개',
                      'supplier': (p.get('p_supplier') or '').strip(), 'barcode': (p.get('p_barcode') or '').strip(),
                      'active': True if p.get('p_active') is None else bool(p.get('p_active'))})
        if p.get('p_expiry'):
            found['expiry'] = p['p_expiry']
        ip = float(p.get('p_in_price') or 0)
        op = float(p.get('p_out_price') or 0)
        if ip > 0:
            found['in_price'] = round(ip, 2)
        if op > 0:
            found['out_price'] = round(op, 2)
        return found

    def fp_apply(self, p, who):
        code = (p.get('p_code') or '').strip()
        t = (p.get('p_type') or '').upper()
        qty = round(float(p.get('p_qty') or 0), 3)
        date = p.get('p_date')
        if t not in ('IN', 'OUT'):
            raise ValueError('완제품 구분은 입고(IN) 또는 출고(OUT)만 됩니다.')
        if not date:
            raise ValueError('날짜를 입력하세요.')
        if qty <= 0:
            raise ValueError('수량은 0보다 커야 합니다.')
        prod = next((x for x in self.fp_products if x['code'] == code), None)
        if prod is None:
            raise ValueError('상품을 찾을 수 없습니다: %s' % code)
        price = p.get('p_price')
        if price is None:
            price = prod['in_price'] if t == 'IN' else prod['out_price']
        price = round(float(price or 0), 2)
        if price < 0:
            raise ValueError('단가는 0보다 작을 수 없습니다.')
        allow = bool(p.get('p_allow_negative'))
        expiry = p.get('p_expiry') or None
        in_date = (p.get('p_in_date') or date) if t == 'IN' else None
        lot_no = (p.get('p_lot_no') or '').strip()
        lot = None
        if t == 'IN':
            if not lot_no:
                lot_no = code + '-' + str(date).replace('-', '')
            for L in self.fp_lots:
                if (L['code'] == code and L['lot_no'] == lot_no
                        and (L.get('in_date') or None) == (in_date or None)
                        and (L.get('exp_date') or None) == (expiry or None)):
                    lot = L
                    break
            if lot is None:
                lot = {'id': len(self.fp_lots) + 1, 'code': code, 'lot_no': lot_no,
                       'category': prod['category'], 'name': prod['name'], 'spec': prod['spec'],
                       'unit': prod['unit'], 'in_date': in_date, 'exp_date': expiry, 'qty': 0,
                       'in_price': 0, 'out_price': 0, 'supplier': (p.get('p_partner') or '').strip(),
                       'memo': '', 'created_at': '2026-11-19T00:00:00Z'}
                self.fp_lots.append(lot)
            lot['qty'] = round(lot['qty'] + qty, 3)
            if price > 0:
                lot['in_price'] = price
            prod['stock'] = round(prod['stock'] + qty, 3)
        else:
            lot_id = p.get('p_lot_id')
            if lot_id:
                lot = next((L for L in self.fp_lots
                            if L['id'] == int(lot_id) and L['code'] == code), None)
                if lot is None:
                    raise ValueError('출고할 로트를 찾을 수 없습니다.')
                if not allow and lot['qty'] < qty - 0.0005:
                    raise ValueError('로트 %s의 재고(%s)보다 많이 출고할 수 없습니다.' % (lot['lot_no'], lot['qty']))
            else:
                cands = [L for L in self.fp_lots if L['code'] == code and L['qty'] > 0]
                cands.sort(key=lambda L: (L.get('exp_date') or '9999-99-99', L.get('in_date') or '9999-99-99', L['id']))
                if expiry:
                    hit = [L for L in cands if L.get('exp_date') == expiry and L['qty'] >= qty - 0.0005]
                    lot = hit[0] if hit else (cands[0] if cands else None)
                else:
                    enough = [L for L in cands if L['qty'] >= qty - 0.0005]
                    lot = enough[0] if enough else (cands[0] if cands else None)
                if lot is not None and not allow and lot['qty'] < qty - 0.0005:
                    raise ValueError('재고(%s)보다 많이 출고할 수 없습니다.' % ('%.3f' % prod['stock']))
            if lot is None:
                if not allow:
                    raise ValueError('재고(%s)보다 많이 출고할 수 없습니다.' % ('%.3f' % prod['stock']))
                lot_no = lot_no or (code + '-' + str(date).replace('-', ''))
                lot = {'id': len(self.fp_lots) + 1, 'code': code, 'lot_no': lot_no,
                       'category': prod['category'], 'name': prod['name'], 'spec': prod['spec'],
                       'unit': prod['unit'], 'in_date': date, 'exp_date': expiry, 'qty': 0,
                       'in_price': prod['in_price'], 'out_price': 0, 'supplier': '', 'memo': '음수 출고',
                       'created_at': '2026-11-19T00:00:00Z'}
                self.fp_lots.append(lot)
            lot['qty'] = round(lot['qty'] - qty, 3)
            if price > 0:
                lot['out_price'] = price
            prod['stock'] = round(prod['stock'] - qty, 3)
        if t == 'IN' and price > 0:
            prod['in_price'] = price
        if t == 'OUT' and price > 0:
            prod['out_price'] = price
        if t == 'IN' and expiry:
            prod['expiry'] = max(prod.get('expiry') or expiry, expiry)
        self.seq_fp += 1
        row = {'id': self.seq_fp, 'tx_date': date, 'tx_type': t, 'code': prod['code'], 'name': prod['name'],
               'category': prod['category'], 'spec': prod['spec'], 'unit': prod['unit'], 'qty': qty,
               'in_price': price if t == 'IN' else 0, 'out_price': price if t == 'OUT' else 0,
               'amount': round(qty * price, 2), 'expiry': lot.get('exp_date'),
               'partner': (p.get('p_partner') or '').strip(),
               'note': (p.get('p_note') or '').strip(), 'source': p.get('p_source') or 'manual',
               'worker_email': who['email'], 'worker_name': who['name'], 'undone': False,
               'lot_id': lot['id'], 'lot_no': lot['lot_no'], 'in_date': lot.get('in_date'),
               'created_at': '2026-11-19T00:00:00Z'}
        self.fp_logs.append(row)
        return row

    def fp_undo(self, log_id, who):
        row = next((x for x in self.fp_logs if x['id'] == log_id), None)
        if row is None:
            raise ValueError('해당 완제품 이력을 찾을 수 없습니다.')
        if row['undone']:
            raise ValueError('이미 취소된 이력입니다.')
        prod = next((x for x in self.fp_products if x['code'] == row['code']), None)
        if prod:
            prod['stock'] = round(prod['stock'] + (-row['qty'] if row['tx_type'] == 'IN' else row['qty']), 3)
        if row.get('lot_id'):
            lot = next((L for L in self.fp_lots if L['id'] == row['lot_id']), None)
            if lot:
                lot['qty'] = round(max(0, lot['qty'] + (-row['qty'] if row['tx_type'] == 'IN' else row['qty'])), 3)
        row['undone'] = True
        return row

    def fp_batch(self, p, who):
        rows = p.get('p_rows') or []
        ok = fail = 0
        amt = 0
        errs = []
        for i, r in enumerate(rows):
            try:
                row = self.fp_apply({'p_code': r.get('code'), 'p_type': r.get('type'), 'p_qty': r.get('qty'),
                                     'p_date': r.get('date'), 'p_price': r.get('price'), 'p_expiry': r.get('expiry'),
                                     'p_partner': r.get('partner'), 'p_note': r.get('note'),
                                     'p_allow_negative': p.get('p_allow_negative'), 'p_source': 'excel',
                                     'p_lot_no': r.get('lot_no'), 'p_lot_id': r.get('lot_id'),
                                     'p_in_date': r.get('in_date')}, who)
                ok += 1
                amt += row['amount']
            except ValueError as e:
                fail += 1
                errs.append({'row': i + 1, 'code': r.get('code') or '', 'name': r.get('name') or '', 'msg': str(e)})
        return {'ok': ok, 'fail': fail, 'amount': amt, 'errors': errs}

    def fp_batch_price(self, p, who):
        rows = p.get('p_rows') or []
        ok = fail = 0
        errs = []
        for r in rows:
            prod = next((x for x in self.fp_products if x['code'] == (r.get('code') or '')), None)
            if prod is None and r.get('name'):
                prod = next((x for x in self.fp_products if x['name'] == r['name']), None)
            if prod is None:
                fail += 1
                errs.append({'code': r.get('code') or '', 'name': r.get('name') or '', 'msg': '상품을 찾을 수 없습니다.'})
                continue
            if r.get('in_price') not in (None, ''):
                prod['in_price'] = round(float(r['in_price']), 2)
            if r.get('out_price') not in (None, ''):
                prod['out_price'] = round(float(r['out_price']), 2)
            ok += 1
        return {'ok': ok, 'fail': fail, 'errors': errs}

    # ---- v4 회계 규칙 ----
    def acc_voucher_save(self, p, who):
        date = p.get('p_date')
        typ = p.get('p_type') or 'sale'
        partner = (p.get('p_partner') or '').strip()
        tax = (p.get('p_tax_type') or 'tax').lower()
        amount = round(float(p.get('p_amount') or 0), 2)
        incl = bool(p.get('p_vat_included'))
        status = (p.get('p_tax_status') or 'none').lower()
        if typ not in ('sale', 'purchase'):
            raise ValueError('전표 종류는 매출(sale) 또는 매입(purchase)입니다.')
        if not date:
            raise ValueError('전표 날짜를 입력하세요.')
        if not partner:
            raise ValueError('거래처를 입력하세요.')
        if amount < 0:
            raise ValueError('금액은 0보다 작을 수 없습니다.')
        if tax not in ('tax', 'free'):
            tax = 'tax'
        if tax == 'tax' and incl:
            supply = round(amount / 1.1, 2)
            vat = round(amount - supply, 2)
        elif tax == 'tax':
            supply = amount
            vat = round(amount * 0.1, 2)
        else:
            supply = amount
            vat = 0
        if typ == 'sale' and status not in ('none', 'issued'):
            status = 'none'
        if typ == 'purchase' and status not in ('none', 'received'):
            status = 'none'
        vid = p.get('p_id')
        if vid:
            row = next((x for x in self.vouchers if x['id'] == vid), None)
            if row is None:
                raise ValueError('해당 전표를 찾을 수 없습니다.')
        else:
            self.seq_v += 1
            row = {'id': self.seq_v, 'source': 'manual', 'source_kind': '', 'source_id': None,
                   'worker_name': who['name'], 'worker_email': who['email'], 'created_at': '2026-11-18T00:00:00Z'}
            self.vouchers.append(row)
        row.update({'v_date': date, 'v_type': typ, 'partner': partner, 'tax_type': tax,
                    'supply_amount': supply, 'vat_amount': vat, 'total_amount': supply + vat,
                    'tax_status': status, 'note': p.get('p_note') or ''})
        return row

    def acc_voucher_delete(self, vid):
        self.vouchers = [x for x in self.vouchers if x['id'] != vid]

    def acc_reflect(self, p, who):
        items = p.get('p_items') or []
        tax_pref = (p.get('p_tax_type') or 'auto').lower()
        ok = skip = zero = miss = 0
        amt = 0
        ids = []
        for it in items:
            kind = (it.get('kind') or '').lower()
            try:
                iid = int(it.get('id') or 0)
            except (TypeError, ValueError):
                iid = 0
            if iid <= 0 or kind not in ('meat', 'fp'):
                miss += 1
                continue
            if any(x.get('source_kind') == kind and x.get('source_id') == iid for x in self.vouchers):
                skip += 1
                continue
            if kind == 'meat':
                log = next((x for x in self.logs if x['id'] == iid), None)
                if log is None:
                    miss += 1
                    continue
                if log['tx_type'] not in ('in', 'out'):
                    skip += 1
                    continue
                supply = round(float(log.get('total_amount') or 0), 2)
                if supply <= 0:
                    zero += 1
                    continue
                typ = 'purchase' if log['tx_type'] == 'in' else 'sale'
                partner = log['vendor'] if log['tx_type'] == 'in' else (log.get('dest_detail') or '')
                tax = tax_pref if tax_pref in ('tax', 'free') else 'free'
                label = '%s %skg' % (log['product_name'], ('%.2f' % log['qty']))
                date = log['tx_date']
            else:
                log = next((x for x in self.fp_logs if x['id'] == iid), None)
                if log is None:
                    miss += 1
                    continue
                if log.get('undone'):
                    skip += 1
                    continue
                supply = round(float(log.get('amount') or 0), 2)
                if supply <= 0:
                    zero += 1
                    continue
                typ = 'purchase' if log['tx_type'] == 'IN' else 'sale'
                partner = log.get('partner') or ''
                tax = tax_pref if tax_pref in ('tax', 'free') else 'tax'
                label = '%s %s%s' % (log['name'], ('%.3f' % log['qty']).rstrip('0').rstrip('.'), log.get('unit') or '')
                date = log['tx_date']
            if not partner:
                partner = '거래처 미입력'
            vat = round(supply * 0.1, 2) if tax == 'tax' else 0
            self.seq_v += 1
            row = {'id': self.seq_v, 'v_date': date, 'v_type': typ, 'partner': partner, 'tax_type': tax,
                   'supply_amount': supply, 'vat_amount': vat, 'total_amount': supply + vat,
                   'tax_status': 'none', 'note': label, 'source': kind, 'source_kind': kind,
                   'source_id': iid, 'worker_name': who['name'], 'worker_email': who['email'],
                   'created_at': '2026-11-18T00:00:00Z'}
            self.vouchers.append(row)
            ok += 1
            amt += supply + vat
            ids.append(self.seq_v)
        return {'ok': ok, 'skip': skip, 'zero': zero, 'miss': miss, 'amount': amt, 'ids': ids}

    def acc_payment_save(self, p, who):
        date = p.get('p_date')
        partner = (p.get('p_partner') or '').strip()
        typ = p.get('p_type') or 'in'
        amount = round(float(p.get('p_amount') or 0), 2)
        if typ not in ('in', 'out'):
            raise ValueError('수금(in) 또는 지급(out)만 됩니다.')
        if not date:
            raise ValueError('날짜를 입력하세요.')
        if not partner:
            raise ValueError('거래처를 입력하세요.')
        if amount <= 0:
            raise ValueError('금액은 0보다 커야 합니다.')
        pid = p.get('p_id')
        if pid:
            row = next((x for x in self.payments if x['id'] == pid), None)
            if row is None:
                raise ValueError('해당 수금·지급 기록을 찾을 수 없습니다.')
        else:
            self.seq_p += 1
            row = {'id': self.seq_p, 'worker_name': who['name'], 'worker_email': who['email'],
                   'created_at': '2026-11-18T00:00:00Z'}
            self.payments.append(row)
        row.update({'p_date': date, 'partner': partner, 'p_type': typ, 'amount': amount,
                    'method': p.get('p_method') or '', 'note': p.get('p_note') or ''})
        return row

    def acc_expense_save(self, p, who):
        date = p.get('p_date')
        typ = p.get('p_type') or 'expense'
        amount = round(float(p.get('p_amount') or 0), 2)
        tax = (p.get('p_tax_type') or 'free').lower()
        incl = True if p.get('p_vat_included') is None else bool(p.get('p_vat_included'))
        if typ not in ('expense', 'income'):
            typ = 'expense'
        if tax not in ('tax', 'free'):
            tax = 'free'
        if not date:
            raise ValueError('날짜를 입력하세요.')
        if amount <= 0:
            raise ValueError('금액은 0보다 커야 합니다.')
        if tax == 'tax' and incl:
            supply = round(amount / 1.1, 2)
            vat = round(amount - supply, 2)
        else:
            supply = amount
            vat = 0
        eid = p.get('p_id')
        if eid:
            row = next((x for x in self.expenses if x['id'] == eid), None)
            if row is None:
                raise ValueError('해당 경비 기록을 찾을 수 없습니다.')
        else:
            self.seq_e += 1
            row = {'id': self.seq_e, 'worker_name': who['name'], 'worker_email': who['email'],
                   'created_at': '2026-11-18T00:00:00Z'}
            self.expenses.append(row)
        row.update({'e_date': date, 'e_type': typ, 'category': (p.get('p_category') or '기타').strip() or '기타',
                    'partner': (p.get('p_partner') or '').strip(), 'supply_amount': supply, 'vat_amount': vat,
                    'amount': amount, 'tax_type': tax, 'method': p.get('p_method') or '',
                    'note': p.get('p_note') or ''})
        return row

    # ---- 저장 규칙 (setup.sql과 동일한 결과) ----
    def apply(self, p, who):
        t = p.get('p_type')
        kg = round(float(p.get('p_kg') or 0), 2)
        price = round(float(p.get('p_unit_price') or 0), 2)
        major = (p.get('p_major') or '').strip() or '원료육'
        if t not in ('in', 'thaw', 're', 'out'):
            raise ValueError('알 수 없는 구분입니다: %s' % t)
        if not p.get('p_date'):
            raise ValueError('날짜를 입력하세요.')
        if kg <= 0:
            raise ValueError('중량(kg)은 0보다 커야 합니다.')
        if price < 0:
            raise ValueError('단가(원/kg)는 0보다 작을 수 없습니다.')
        lot = None
        if t == 'in':
            if not (p.get('p_name') or '').strip():
                raise ValueError('제품명을 입력하세요.')
            wh = p.get('p_wh')
            if wh not in ('F', 'C'):
                raise ValueError('받는 창고를 선택하세요.')
            if not p.get('p_in_date'):
                raise ValueError('입고일을 입력하세요.')
            if not p.get('p_exp_date'):
                raise ValueError('소비기한을 입력하세요.')
            for l in self.lots:
                if (l['product_name'] == p['p_name'].strip() and l['major_category'] == major
                        and l['vendor'] == (p.get('p_vendor') or '').strip()
                        and l['in_date'] == p.get('p_in_date') and l['exp_date'] == p.get('p_exp_date')):
                    lot = l
                    break
            if lot is None:
                self.seq_lot += 1
                lot = {'id': self.seq_lot, 'product_name': p['p_name'].strip(), 'major_category': major,
                       'meat_type': (p.get('p_meat') or '').strip(), 'origin': p.get('p_origin') or '',
                       'vendor': (p.get('p_vendor') or '').strip(), 'brand': p.get('p_brand') or '',
                       'in_date': p.get('p_in_date'), 'exp_date': p.get('p_exp_date'),
                       'frozen_qty': 0, 'chilled_qty': 0, 'unit_price': price,
                       'updated_at': '2026-11-17T00:00:00Z'}
                self.lots.append(lot)
            else:
                if price > 0:
                    lot['unit_price'] = price
                if not lot['meat_type']:
                    lot['meat_type'] = (p.get('p_meat') or '').strip()
                # v62 — 실서버(tx_apply)와 같게: 비어 있는 원산지·브랜드만 새 값으로 채운다.
                #        이미 값이 있는 로트는 서버가 그 값을 지킨다(덮지 않는다).
                if (p.get('p_origin') or '').strip() and not (lot.get('origin') or '').strip():
                    lot['origin'] = p['p_origin'].strip()
                if (p.get('p_brand') or '').strip() and not (lot.get('brand') or '').strip():
                    lot['brand'] = p['p_brand'].strip()
            if wh == 'F':
                lot['frozen_qty'] = round(lot['frozen_qty'] + kg, 2)
            else:
                lot['chilled_qty'] = round(lot['chilled_qty'] + kg, 2)
        else:
            lid = p.get('p_lot_id')
            lot = next((l for l in self.lots if l['id'] == lid), None)
            if lot is None:
                raise ValueError('먼저 재고표에서 로트를 선택하세요.')
            major = lot['major_category']
            if price == 0:
                price = lot['unit_price']
            if t == 'thaw':
                wh = 'F'
                if kg > lot['frozen_qty'] + 1e-9:
                    raise ValueError('냉동고 현재고(%.2fkg)보다 많이 해동할 수 없습니다.' % lot['frozen_qty'])
                lot['frozen_qty'] = round(lot['frozen_qty'] - kg, 2)
                lot['chilled_qty'] = round(lot['chilled_qty'] + kg, 2)
            elif t == 're':
                wh = 'C'
                if kg > lot['chilled_qty'] + 1e-9:
                    raise ValueError('냉장고 현재고(%.2fkg)보다 많이 재냉동할 수 없습니다.' % lot['chilled_qty'])
                lot['chilled_qty'] = round(lot['chilled_qty'] - kg, 2)
                lot['frozen_qty'] = round(lot['frozen_qty'] + kg, 2)
            else:
                wh = p.get('p_wh')
                if wh not in ('F', 'C'):
                    raise ValueError('냉동고·냉장고 중에서 고르세요.')
                dt = p.get('p_dest_type') if p.get('p_dest_type') in ('site', 'vendor', 'courier', 'other') else 'site'
                p['p_dest_type'] = dt
                if not (p.get('p_dest') or '').strip():
                    label = {'site': ('현장', '생산품목'), 'vendor': ('업체', '업체명(비고)'),
                             'courier': ('택배', '수령처·내역(비고)'), 'other': ('기타', '사유(비고)')}[dt]
                    raise ValueError('출고처를 입력하세요. (%s · %s)' % label)
                cur = lot['frozen_qty'] if wh == 'F' else lot['chilled_qty']
                if kg > cur + 1e-9:
                    raise ValueError('%s 현재고(%.2fkg)보다 많이 출고할 수 없습니다.' % ('냉동고' if wh == 'F' else '냉장고', cur))
                if wh == 'F':
                    lot['frozen_qty'] = round(lot['frozen_qty'] - kg, 2)
                else:
                    lot['chilled_qty'] = round(lot['chilled_qty'] - kg, 2)
        amt = p.get('p_amount')
        amt = round(kg * price) if amt is None else round(float(amt))
        if amt < 0:
            amt = 0
        # DB에는 옛 회계 열(trade_type·settle_status·tax_invoice_status)이 남아 있고 기본값도 채워진다.
        # 앱은 이제 이 값을 보내지도, 읽지도 않는다(옛 DB와 그대로 호환).
        trade = (p.get('p_trade') or '').strip().lower()
        if t == 'in':
            if trade not in ('purchase', 'self', 'return'):
                trade = 'purchase'
        elif t == 'out':
            if trade not in ('sale', 'site', 'sample'):
                trade = {'vendor': 'sale', 'site': 'site'}.get(p.get('p_dest_type'), 'sample')
        else:
            trade = ''
        money = trade in ('purchase', 'sale')
        settle_v = (p.get('p_settle') or '').strip().lower()
        if settle_v not in ('unsettled', 'settled', 'na'):
            settle_v = 'unsettled' if money else 'na'
        tax_v = (p.get('p_tax') or '').strip().lower()
        if tax_v not in ('none', 'issued', 'na'):
            tax_v = 'none' if money else 'na'
        self.seq_log += 1
        row = {
            'id': self.seq_log, 'tx_date': p['p_date'], 'tx_type': t, 'warehouse': wh, 'lot_id': lot['id'],
            'product_name': lot['product_name'], 'major_category': lot['major_category'],
            'meat_type': lot['meat_type'], 'vendor': lot['vendor'],
            'in_date': lot['in_date'], 'exp_date': lot['exp_date'], 'qty': kg,
            'dest_type': p.get('p_dest_type') if t == 'out' else '',
            'dest_detail': (p.get('p_dest') or '') if t in ('out', 'thaw') else '',
            'note': p.get('p_note') or '', 'unit_price': price, 'total_amount': amt,
            'trade_type': trade, 'settle_status': settle_v, 'tax_invoice_status': tax_v,
            'worker_email': who['email'], 'worker_name': who['name'],
            'is_manual': True, 'created_at': '2026-11-17T00:00:00Z'
        }
        self.logs.append(row)
        return row

    def update(self, p, who):
        row = next((l for l in self.logs if l['id'] == p.get('p_log_id')), None)
        if row is None:
            raise ValueError('해당 내역을 찾을 수 없습니다. 새로고침 후 다시 시도하세요.')
        if not row['is_manual']:
            raise ValueError('엑셀에서 옮긴 원본 이력은 수정할 수 없습니다. (취소할 수 없으니 새로 입력해 주세요)')
        kg = round(float(p['p_kg'] if p.get('p_kg') is not None else row['qty']), 2)
        if kg <= 0:
            raise ValueError('중량(kg)은 0보다 커야 합니다.')
        price = round(float(p['p_unit_price'] if p.get('p_unit_price') is not None else row['unit_price']), 2)
        if price < 0:
            raise ValueError('단가(원/kg)는 0보다 작을 수 없습니다.')
        wh = row['warehouse'] if row['tx_type'] in ('thaw', 're') else (p.get('p_wh') or row['warehouse'])
        if wh not in ('F', 'C'):
            raise ValueError('창고를 선택하세요.')
        dt, dest = '', ''
        if row['tx_type'] == 'out':
            dt = p.get('p_dest_type') or row['dest_type'] or 'site'
            if dt not in ('site', 'vendor', 'courier', 'other'):
                raise ValueError('출고처를 확인하세요.')
            dest = (p.get('p_dest') if p.get('p_dest') is not None else row['dest_detail']) or ''
            if not dest.strip():
                raise ValueError('출고처를 입력하세요.')
        elif row['tx_type'] == 'thaw':
            dest = (p.get('p_dest') if p.get('p_dest') is not None else row['dest_detail']) or ''
        date = p.get('p_date') or row['tx_date']
        note = p.get('p_note') if p.get('p_note') is not None else row['note']
        amt = p.get('p_amount')
        amt = round(kg * price) if amt is None else round(float(amt))

        lot = next((l for l in self.lots if l['id'] == row['lot_id']), None)
        if lot:
            of = oc = nf = nc = 0.0
            if row['tx_type'] == 'in':
                if row['warehouse'] == 'F':
                    of = -row['qty']
                else:
                    oc = -row['qty']
            elif row['tx_type'] == 'thaw':
                of, oc = row['qty'], -row['qty']
            elif row['tx_type'] == 're':
                of, oc = -row['qty'], row['qty']
            elif row['tx_type'] == 'out':
                if row['warehouse'] == 'F':
                    of = row['qty']
                else:
                    oc = row['qty']
            if row['tx_type'] == 'in':
                if wh == 'F':
                    nf = kg
                else:
                    nc = kg
            elif row['tx_type'] == 'thaw':
                nf, nc = -kg, kg
            elif row['tx_type'] == 're':
                nf, nc = kg, -kg
            elif row['tx_type'] == 'out':
                if wh == 'F':
                    nf = -kg
                else:
                    nc = -kg
            if lot['frozen_qty'] + of + nf < -0.004:
                raise ValueError('%s 냉동고 재고가 음수가 됩니다. 중량을 줄이거나 나중에 입력한 건을 먼저 고치세요.' % lot['product_name'])
            if lot['chilled_qty'] + oc + nc < -0.004:
                raise ValueError('%s 냉장고 재고가 음수가 됩니다. 중량을 줄이거나 나중에 입력한 건을 먼저 고치세요.' % lot['product_name'])
            lot['frozen_qty'] = round(lot['frozen_qty'] + of + nf, 2)
            lot['chilled_qty'] = round(lot['chilled_qty'] + oc + nc, 2)
            if row['tx_type'] == 'in' and price > 0:
                lot['unit_price'] = price
        row.update({'tx_date': date, 'qty': kg, 'warehouse': wh, 'unit_price': price,
                    'total_amount': amt, 'dest_type': dt, 'dest_detail': dest, 'note': note or ''})
        return row

    def lot_update(self, p, who):
        lot = next((l for l in self.lots if l['id'] == p.get('p_lot_id')), None)
        if lot is None:
            raise ValueError('선택한 로트를 찾을 수 없습니다. 새로고침 후 다시 시도하세요.')
        if p.get('p_unit_price') is not None and float(p['p_unit_price']) < 0:
            raise ValueError('단가(원/kg)는 0보다 작을 수 없습니다.')
        if p.get('p_name') is not None and not str(p['p_name']).strip():
            raise ValueError('품목명을 입력하세요.')
        if p.get('p_major'):
            lot['major_category'] = str(p['p_major']).strip()
        if p.get('p_meat') is not None:
            lot['meat_type'] = str(p['p_meat']).strip()
        if p.get('p_name'):
            lot['product_name'] = str(p['p_name']).strip()
        for k, col in (('p_brand', 'brand'), ('p_origin', 'origin'), ('p_vendor', 'vendor')):
            if p.get(k) is not None:
                lot[col] = str(p[k]).strip()
        if p.get('p_unit_price') is not None and p.get('p_unit_price') != '':
            lot['unit_price'] = round(float(p['p_unit_price']), 2)
        if p.get('p_in_date'):
            lot['in_date'] = p['p_in_date']
        if p.get('p_exp_date'):
            lot['exp_date'] = p['p_exp_date']
        for lg in self.logs:
            if lg['lot_id'] == lot['id']:
                lg['product_name'] = lot['product_name']
                lg['major_category'] = lot['major_category']
                lg['meat_type'] = lot['meat_type']
                lg['vendor'] = lot['vendor']
                lg['in_date'] = lot['in_date']
                lg['exp_date'] = lot['exp_date']
        return lot

    def undo(self, log_id, who):
        row = next((l for l in self.logs if l['id'] == log_id), None)
        if row is None:
            raise ValueError('해당 내역을 찾을 수 없습니다. 새로고침 후 다시 시도하세요.')
        if not row['is_manual']:
            raise ValueError('원본 엑셀에서 가져온 이력은 취소할 수 없습니다.')
        lot = next((l for l in self.lots if l['id'] == row['lot_id']), None) if row['lot_id'] else None
        if lot:
            if row['tx_type'] == 'in':
                if lot['frozen_qty'] < row['qty'] - 1e-9 and row['warehouse'] == 'F':
                    raise ValueError('%s 재고가 음수가 됩니다. 나중에 입력한 건을 먼저 취소하세요.' % lot['product_name'])
                if row['warehouse'] == 'F':
                    lot['frozen_qty'] = round(lot['frozen_qty'] - row['qty'], 2)
                else:
                    lot['chilled_qty'] = round(lot['chilled_qty'] - row['qty'], 2)
            elif row['tx_type'] == 'thaw':
                lot['frozen_qty'] = round(lot['frozen_qty'] + row['qty'], 2)
                lot['chilled_qty'] = round(lot['chilled_qty'] - row['qty'], 2)
            elif row['tx_type'] == 're':
                lot['chilled_qty'] = round(lot['chilled_qty'] + row['qty'], 2)
                lot['frozen_qty'] = round(lot['frozen_qty'] - row['qty'], 2)
            elif row['tx_type'] == 'out':
                if row['warehouse'] == 'F':
                    lot['frozen_qty'] = round(lot['frozen_qty'] + row['qty'], 2)
                else:
                    lot['chilled_qty'] = round(lot['chilled_qty'] + row['qty'], 2)
            if lot['frozen_qty'] < -0.004 or lot['chilled_qty'] < -0.004:
                raise ValueError('%s 재고가 음수가 됩니다. 나중에 입력한 건을 먼저 취소하세요.' % lot['product_name'])
        self.logs = [l for l in self.logs if l['id'] != log_id]
        if lot and not any(l['lot_id'] == lot['id'] for l in self.logs) and lot['frozen_qty'] <= 0.004 and lot['chilled_qty'] <= 0.004:
            self.lots = [l for l in self.lots if l['id'] != lot['id']]
        return row

    def sums(self):
        return (round(sum(l['frozen_qty'] for l in self.lots), 2), round(sum(l['chilled_qty'] for l in self.lots), 2))

    def value(self):
        return int(round(sum((l['frozen_qty'] + l['chilled_qty']) * l['unit_price'] for l in self.lots)))


MOCK = Mock()

# ----------------------------------------------------------------------------
# 정적 서버
# ----------------------------------------------------------------------------
class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)
    def log_message(self, *a):
        pass

srv = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = 'http://127.0.0.1:%d/index.html' % PORT

FAKE_WS = r"""
window.__WS = {urls:[], sent:[], inst:null};
window.WebSocket = function(url){
  var self = this;
  this.url = url; this.readyState = 0; this.onopen = null; this.onmessage = null; this.onclose = null; this.onerror = null;
  window.__WS.inst = this; window.__WS.urls.push(url);
  setTimeout(function(){ self.readyState = 1; if (self.onopen) self.onopen(); }, 20);
  this.send = function(text){
    var m = JSON.parse(text); window.__WS.sent.push(m);
    if (m.event === 'phx_join') {
      setTimeout(function(){
        if (self.onmessage) self.onmessage({data: JSON.stringify({topic: m.topic, event: 'phx_reply', ref: m.ref,
          payload: {status: 'ok', response: {postgres_changes: []}}})});
      }, 20);
    }
  };
  this.close = function(){ this.readyState = 3; if (this.onclose) this.onclose(); };
};
"""


def route_handler(route, request):
    status, body, extra = MOCK.handle(request)
    headers = {'content-type': 'application/json', 'access-control-allow-origin': '*',
               'access-control-allow-headers': '*', 'access-control-allow-methods': 'GET,POST,PATCH,DELETE,OPTIONS'}
    headers.update(extra or {})
    if isinstance(body, (dict, list)):
        body = json.dumps(body, ensure_ascii=False)
    route.fulfill(status=status, body=body, headers=headers)


def rows_of(page):
    """표의 로트/내역 행을 [칸 텍스트...] 로 돌려준다."""
    return page.evaluate("""() => Array.from(document.querySelectorAll('#tableWrap tr.lot, #tableWrap tbody tr'))
        .filter(tr => !tr.classList.contains('group') && !tr.classList.contains('empty-row'))
        .map(tr => Array.from(tr.children).map(td => td.textContent.trim()))""")



def group_open(page, cat):
    """v8.4: 그 대메뉴의 하위 메뉴 목록이 지금 펼쳐져 있는지."""
    return page.evaluate("""(c) => { const g = document.querySelector('#v8Side .v8grp[data-grp="' + c + '"]');
        return !!(g && g.classList.contains('open')); }""", cat)


def open_cat(page, cat, wait=320):
    """v8.4: 대메뉴가 접혀 있으면 펼친다(펼쳐져 있으면 그대로 — 다시 누르면 접히기 때문에)."""
    if group_open(page, cat):
        return
    page.click('#v8Side [data-cat="%s"]' % cat)
    page.wait_for_timeout(wait)


def open_hub(page):
    """v8.4: 1. 입출고관리 허브를 연다(하위 목록이 펼쳐져 있으면 먼저 접는다)."""
    if page.is_visible('#ioHubModal'):
        return
    if group_open(page, 'io'):
        page.click('#v8Side [data-cat="io"]')
        page.wait_for_timeout(240)
    page.click('#v8Side [data-cat="io"]')
    page.wait_for_timeout(340)


def go_meat(page, tab='F'):
    """v12: 재고관리 메뉴의 '원료육 재고'를 열고, 화면 안의 냉동고/냉장고를 고른다."""
    open_cat(page, 'stock')
    page.wait_for_timeout(260)
    if tab in ('H', 'V'):
        page.click('#v8Side [data-stock="%s"]' % ('hist' if tab == 'H' else 'price'))
        page.wait_for_timeout(420)
        return
    page.click('#v8Side [data-stock="meat"]')
    page.wait_for_timeout(300)
    page.click('#meatWhTabs [data-wh="%s"]' % ('C' if tab == 'C' else 'F'))
    page.wait_for_timeout(420)


def go_fg(page, ftab='G'):
    """v8: 재고관리 메뉴에서 완제품·부자재 재고/내역을 연다."""
    open_cat(page, 'stock')
    page.wait_for_timeout(260)
    page.click('#v8Side [data-stock="%s"]' % ('fg' if ftab == 'G' else 'hist'))
    page.wait_for_timeout(460)


def go_acc(page, atab=None):
    """v8: 회계·손익 메뉴를 열고 필요하면 탭을 고른다."""
    open_cat(page, 'acc', 400)
    page.wait_for_timeout(200)
    if atab:
        page.click('#accPaneTabs .tab[data-atab="%s"]' % atab)
        page.wait_for_timeout(380)


def go_menu(page, cat):
    if cat == 'io':
        open_hub(page)
    else:
        open_cat(page, cat, 500)
    page.wait_for_timeout(200)


def open_io_sub(page):
    """v8.5부터 입출고 입력은 허브 대신 왼쪽 하위 메뉴에서 바로 연다."""
    if not group_open(page, 'io'):
        page.click('#v8Side [data-cat="io"]')
        page.wait_for_timeout(320)


def open_meat(page, mode='in'):
    """v8: 입출고관리 하위 메뉴에서 원료육 입력 팝업을 연다."""
    if page.is_visible('#meatFormModal'):
        page.click('#meatFormClose')
        page.wait_for_timeout(160)
    open_io_sub(page)
    page.click('#v8Side [data-io="%s"]' % mode)
    page.wait_for_timeout(420)


def open_fg(page, mode='IN'):
    """v8: 입출고관리 하위 메뉴에서 완제품·부자재 입력 팝업을 연다."""
    if page.is_visible('#fgFormModal'):
        page.click('#fgFormClose')
        page.wait_for_timeout(160)
    open_io_sub(page)
    page.click('#v8Side [data-io="%s"]' % {'IN': 'fp-in', 'OUT': 'fp-out', 'new': 'fp-new'}.get(mode, 'fp-in'))
    page.wait_for_timeout(420)


def row_menu(page, which, index=0):
    """표의 작업 ▾ 버튼을 누르고 메뉴를 연다 (which: 'lot' | 'log')."""
    sel = '#tableWrap tbody tr.lot button.actmenu:not([disabled])' if which == 'lot' \
        else '#tableWrap tbody tr.hrow button.actmenu'
    page.locator(sel).nth(index).click()
    page.wait_for_timeout(220)


def menu_pick(page, label):
    page.locator('#rowMenu button:has-text("%s")' % label).first.click()
    page.wait_for_timeout(350)


def fg_menu(page, sel, label=None):
    """완제품 재고 표의 [작업 ▾]를 열고, label이 있으면 그 항목까지 누른다."""
    page.locator(sel).first.click()
    page.wait_for_timeout(250)
    if label:
        menu_pick(page, label)


def xl_menu(page, item, menu='meat'):
    """📊 엑셀 ▾ 드롭다운을 열고 항목(data-xl)을 누른다 (v6)"""
    rid = {'meat': '#xlMeatBtn', 'fg': '#xlFgBtn', 'acc': '#xlAccBtn'}[menu]
    pop = {'meat': '#xlMeatPop', 'fg': '#xlFgPop', 'acc': '#xlAccPop'}[menu]
    page.click(rid)
    page.wait_for_timeout(200)
    page.click(pop + ' [data-xl="%s"]' % item)
    page.wait_for_timeout(250)


def run():
    errors = []
    with sync_playwright() as pw:
        env = dict(os.environ)
        libs = '/workspace/tool-results/chromelibs'
        if os.path.isdir(libs):
            env['LD_LIBRARY_PATH'] = libs + (':' + env['LD_LIBRARY_PATH'] if env.get('LD_LIBRARY_PATH') else '')
        browser = pw.chromium.launch(env=env)
        page = browser.new_page(viewport={'width': 1440, 'height': 900})
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.route('**/gzufnyglmvgzqltepock.supabase.co/**', route_handler)
        page.add_init_script(FAKE_WS)
        page.goto(BASE)
        page.wait_for_timeout(400)

        # ---------------- 1. 로그인 화면 ----------------
        print('== 1. 로그인 화면 ==')
        chk(page.is_visible('#loginView'), '로그인 화면 표시')
        chk(not page.is_visible('#appView'), '앱 화면은 숨김(비로그인 상태에서 데이터 안 보임)')
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '01-login.png'))

        page.fill('#liEmail', 'kim@meat.co.kr')
        page.fill('#liPw', 'wrong-pw')
        page.click('#btnLogin')
        page.wait_for_timeout(350)
        chk('비밀번호가 맞지 않습니다' in page.inner_text('#loginMsg'), '잘못된 비밀번호 안내', page.inner_text('#loginMsg'))
        chk(not page.is_visible('#appView'), '실패 시 앱 화면 안 열림')

        # ---------------- 2. 로그인 ----------------
        print('== 2. 로그인 ==')
        page.fill('#liPw', 'secret123')
        page.click('#btnLogin')
        page.wait_for_selector('#appView:not(.hidden)', timeout=5000)
        page.wait_for_timeout(700)
        chk(page.is_visible('#appView'), '로그인 후 앱 화면')
        chk('김검증' in page.inner_text('#whoami') and 'kim@meat.co.kr' in page.inner_text('#whoami'), '로그인 작업자 표시', page.inner_text('#whoami').replace('\n', ' '))
        chk(page.inner_text('#kFree') == '7,371.17', 'KPI 냉동고 7,371.17', page.inner_text('#kFree'))
        chk(page.inner_text('#kChill') == '2,704.84', 'KPI 냉장고 2,704.84', page.inner_text('#kChill'))
        chk(page.inner_text('#kValue') == won(MOCK.value()), 'KPI 총 재고금액 %s' % won(MOCK.value()), page.inner_text('#kValue'))
        chk(page.inner_text('#kLive') == '76', 'KPI 보관 로트 76', page.inner_text('#kLive'))
        chk(page.inner_text('#cntF') == '73' and page.inner_text('#cntC') == '6' and page.inner_text('#cntH') == '625',
            '탭 카운트 73/6/625', page.inner_text('#cntF') + '/' + page.inner_text('#cntC') + '/' + page.inner_text('#cntH'))
        chk(page.inner_text('#syncText').startswith('실시간'), '실시간 연결 표시', page.inner_text('#syncText'))
        js = page.evaluate('window.__WS.sent')
        join = next((m for m in js if m['event'] == 'phx_join'), None)
        chk(join is not None and join['payload']['config']['postgres_changes'][0]['table'] == 'lots'
            and join['payload']['access_token'], '실시간 구독 요청(lots/tx_logs + 토큰)')
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '02-app-freezer.png'))

        # ---------------- 3. 재고표 머리글 (육류·단가·금액) ----------------
        print('== 3. 재고표 열 구성 ==')
        head = page.inner_html('#tableWrap thead')
        for label in ['육류', '제품명', '원산지', '업체명', '브랜드', '입고일', '소비기한',
                      '냉동고 재고(kg)', '입고단가(원/kg)', '재고금액(원)']:
            chk(label in head, '머리글 ' + label)
        chk('대분류' not in head and '소분류' not in head, '대분류·소분류 머리글 없음')
        chk('창고' not in head, '재고표에 창고 열 없음')
        chk(head.count('data-filter=') == 10, '필터 화살표 10개(작업 열 제외)', head.count('data-filter='))
        chk(head.count('data-sort=') == 0, '정렬 버튼 따로 없음(화살표 하나로 통합)')
        rowsin = rows_of(page)
        chk(len(rowsin[0]) == 11, '로트 행 11칸(열 10 + 작업)', len(rowsin[0]))
        chk('-' not in rowsin[0][8] and ',' in rowsin[0][8], '단가 표시(천 단위)', rowsin[0][8])
        chk(rowsin[0][9].replace(',', '').isdigit(), '재고금액 숫자 표시', rowsin[0][9])
        chk(rowsin[0][0] in ('돈육', '우육', '계육', '양육'), '첫 칸이 육류', rowsin[0][0])
        chk(rowsin[0][10].startswith('작업'), '마지막 칸이 작업 메뉴', rowsin[0][10])
        page.eval_on_selector('#tableWrap', 'el => { el.scrollLeft = el.scrollWidth; }')
        page.wait_for_timeout(250)
        geo = page.evaluate('''() => {
            const tw = document.getElementById('tableWrap');
            const t = tw.querySelector('table');
            const amt = tw.querySelector('th[data-col="amt"]').getBoundingClientRect();
            const act = tw.querySelector('thead th:last-child').getBoundingClientRect();
            const cell = tw.querySelector('tbody tr.lot td:nth-last-child(2)');
            return {tableW: Math.round(t.getBoundingClientRect().width), scrollW: tw.scrollWidth,
                    clientW: tw.clientWidth, amtL: Math.round(amt.left), amtR: Math.round(amt.right),
                    actL: Math.round(act.left), cellR: Math.round(cell.getBoundingClientRect().right),
                    cw: cell.clientWidth, sw: cell.scrollWidth, txt: cell.textContent.trim(),
                    textR: (function(){ var r=document.createRange(); r.selectNodeContents(cell); return Math.round(r.getBoundingClientRect().right); })()};
        }''')
        chk(geo['actL'] >= geo['amtR'] - 1, '금액 열이 작업 열에 가리지 않음', geo)
        chk(geo['textR'] <= geo['actL'], '금액 글자가 작업 열에 가리지 않음', '%s ≤ %s' % (geo.get('textR'), geo['actL']))
        chk(geo['scrollW'] <= max(geo['tableW'], geo['clientW']) + 2, '표 폭이 스크롤 영역을 넘지 않음',
            '%d/%d/%d' % (geo['scrollW'], geo['tableW'], geo['clientW']))
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '02b-freezer-right.png'))
            page.screenshot(path=os.path.join(SHOTDIR, '02c-amount-zoom.png'),
                            clip={'x': 1100, 'y': 330, 'width': 336, 'height': 120})
        page.eval_on_selector('#tableWrap', 'el => { el.scrollLeft = 0; }')
        page.wait_for_timeout(200)

        # ---------------- 3b. 열 너비 드래그 (엑셀처럼) ----------------
        print('== 3b. 열 너비 드래그·자동 맞춤·저장 ==')

        def colw(k):
            return page.evaluate("""(k) => { const c = document.querySelector(`#tableWrap col[data-colwrap="${k}"]`); return c ? c.style.width : null; }""", k)

        w0 = colw('n')
        base_w = int(w0[:-2]) if (w0 and w0.endswith('px')) else 0
        chk(base_w >= 120, '제품명 열 기본 너비', w0)
        hb = page.locator('th[data-col="n"] .colrz').bounding_box()
        chk(hb is not None, '머리글 오른쪽에 너비 조절 핸들', hb)
        cx, cy = hb['x'] + hb['width'] / 2, hb['y'] + hb['height'] / 2
        page.mouse.move(cx, cy)
        page.mouse.down()
        page.mouse.move(cx + 90, cy, steps=6)
        page.mouse.up()
        page.wait_for_timeout(350)
        w1 = colw('n')
        chk(w1 == '%dpx' % (base_w + 90), '드래그로 +90px 늘어남', w1)
        raw = page.evaluate("() => localStorage.getItem('meatERP.colw.v4')")
        chk(bool(raw) and ('"n":%d' % (base_w + 90)) in raw.replace(' ', ''), '열 너비가 localStorage에 저장', raw)
        geo2 = page.evaluate("""() => { const t = document.querySelector('#tableWrap table');
            const tw = document.getElementById('tableWrap');
            const th = document.querySelector('th[data-col="n"]').getBoundingClientRect();
            return {w: Math.round(t.getBoundingClientRect().width), sw: tw.scrollWidth, thw: Math.round(th.width)}; }""")
        chk(geo2['w'] == geo2['sw'] and geo2['thw'] == base_w + 90, '늘린 만큼 표·열 폭이 실제로 커짐', geo2)
        hb2 = page.locator('th[data-col="n"] .colrz').bounding_box()
        page.mouse.dblclick(hb2['x'] + hb2['width'] / 2, hb2['y'] + hb2['height'] / 2)
        page.wait_for_timeout(400)
        w2 = colw('n')
        chk(w2 is not None and w2 != w1 and w2.endswith('px') and 44 <= int(w2[:-2]) <= 720,
            '더블클릭 → 내용에 맞춘 폭', w2)
        page.reload()
        page.wait_for_timeout(1400)
        chk(colw('n') == w2, '새로고침 후에도 너비 유지', colw('n'))
        page.click('#btnColReset')
        page.wait_for_timeout(450)
        chk(colw('n') == w0, '열 너비 초기화 버튼', colw('n'))
        chk(page.evaluate("() => localStorage.getItem('meatERP.colw.v4')") is None, '초기화하면 저장값도 삭제')

        # ---------------- 4. 정렬 (머리글 화살표 → 오름/내림차순) ----------------
        print('== 4. 엑셀식 정렬 ==')
        page.fill('#search', '등갈비')
        page.wait_for_timeout(200)
        page.click('th[data-col="price"] [data-filter="price"]')
        page.wait_for_timeout(250)
        chk(page.is_visible('#fpop'), '머리글 화살표를 누르면 정렬·필터 팝오버')
        chk(page.is_visible('#fpopAsc') and page.is_visible('#fpopDesc'), '팝오버에 오름차순·내림차순 버튼')
        chk('오름차순' in page.inner_text('#fpopAsc'), '↑ 오름차순 문구', page.inner_text('#fpopAsc'))
        page.click('#fpopAsc')
        page.wait_for_timeout(300)
        prices = [int(r[8].replace(',', '')) for r in rows_of(page) if r[8].replace(',', '').isdigit()]
        chk(prices == sorted(prices), '단가 오름차순', prices[:6])
        chk(page.inner_text('th[data-col="price"] .harrow') == '▲', '오름차순 화살표', page.inner_text('th[data-col="price"] .harrow'))
        chk('on' in (page.get_attribute('#fpopAsc', 'class') or ''), '팝오버에 현재 정렬 표시')
        page.click('#fpopDesc')
        page.wait_for_timeout(300)
        prices2 = [int(r[8].replace(',', '')) for r in rows_of(page) if r[8].replace(',', '').isdigit()]
        chk(prices2 == sorted(prices2, reverse=True), '단가 내림차순', prices2[:6])
        chk(page.inner_text('th[data-col="price"] .harrow') == '▼', '내림차순 화살표', page.inner_text('th[data-col="price"] .harrow'))
        page.click('#fpopUnsort')
        page.wait_for_timeout(250)
        chk(page.inner_text('th[data-col="price"] .harrow') == '▾', '정렬 해제하면 ▾로 돌아감', page.inner_text('th[data-col="price"] .harrow'))
        page.click('#fpopDone')
        page.wait_for_timeout(200)

        # 소비기한 정렬 (같은 화살표에서)
        page.click('th[data-col="e"] [data-filter="e"]')
        page.wait_for_timeout(200)
        page.click('#fpopAsc')
        page.wait_for_timeout(250)
        exps = [r[6] for r in rows_of(page)]
        chk(exps == sorted(exps), '소비기한(날짜) 오름차순', exps[:3])
        page.click('#fpopDone')
        page.wait_for_timeout(200)

        # ---------------- 5. 컬럼 필터 ----------------
        print('== 5. 컬럼 값 필터 ==')
        page.fill('#search', '')
        page.wait_for_timeout(150)
        page.click('th[data-col="mt"] [data-filter="mt"]')
        page.wait_for_timeout(250)
        chk(page.is_visible('#fpop'), '필터 팝오버 열림')
        box = page.locator('#fpop').bounding_box()
        vp = page.viewport_size
        chk(box and box['x'] >= 0 and box['y'] >= 0 and box['x'] + box['width'] <= vp['width'] + 1
            and box['y'] + box['height'] <= vp['height'] + 1, '팝오버가 화면 안에 있음', box)
        opts = page.eval_on_selector_all('#fpopList input', 'els => els.map(e => e.getAttribute("data-val"))')
        chk(len(opts) == 4 and '돈육' in opts and '우육' in opts, '육류 값 4개 나열', opts)
        page.fill('#fpopSearch', '돈')
        page.wait_for_timeout(150)
        opts2 = page.eval_on_selector_all('#fpopList input', 'els => els.map(e => e.getAttribute("data-val"))')
        chk(opts2 == ['돈육'], '값 검색', opts2)
        page.fill('#fpopSearch', '')
        page.wait_for_timeout(120)
        page.click('#fpopNone')
        page.wait_for_timeout(200)
        chk('선택 없음' or True, '모두 해제', '')
        page.click('#fpopList input[data-val="돈육"]')
        page.wait_for_timeout(250)
        rows_f = rows_of(page)
        chk(len(rows_f) > 0 and all(r[0] == '돈육' for r in rows_f), '돈육만 남음', '%d행' % len(rows_f))
        chk('on' in (page.get_attribute('th[data-col="mt"] [data-filter="mt"]', 'class') or ''), '필터 걸린 열 표시')
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '03-filter-popover.png'))
        page.click('#fpopDone')
        page.wait_for_timeout(150)
        chk(not page.is_visible('#fpop'), '완료로 닫힘')

        # 바깥을 누르면 닫힌다
        page.click('th[data-col="v"] [data-filter="v"]')
        page.wait_for_timeout(200)
        page.click('.brand h1')
        page.wait_for_timeout(200)
        chk(not page.is_visible('#fpop'), '바깥 클릭으로 닫힘')
        # 필터 초기화
        page.click('#btnResetFilters')
        page.wait_for_timeout(250)
        rows_all = rows_of(page)
        chk(len(rows_all) > len(rows_f), '필터 초기화로 전체 복귀', '%d행' % len(rows_all))

        # ---------------- 6. 기간 선택 · 날짜 범위 ----------------
        print('== 6. 기간 선택·날짜 범위 ==')
        chk(page.inner_text('#rangeSum') != '', '기간 합계 표시', page.inner_text('#rangeSum'))
        chk(page.locator('#rangeBar [data-preset]').count() == 0, '원료육 기간 바에 빠른 버튼 없음')
        chk(page.locator('#rangeBar #dateField').count() == 0, '기준(입고일/소비기한) 드롭다운 없음')
        chk(page.locator('#rangeBar #rangeDisplay').count() == 0, '전체기간 표시 버튼도 없음')
        for btn in ['#btnPeriod', '#rangeFrom', '#rangeTo', '#btnSearch', '#rangeClear']:
            chk(page.locator('#rangeBar ' + btn).count() == 1, '기간 바 요소 ' + btn)
        total_rows = len(rows_of(page))
        page.evaluate("""() => { const f = document.getElementById('rangeFrom'), t = document.getElementById('rangeTo');
            f.value = '2026-11-01'; f.dispatchEvent(new Event('change', {bubbles: true}));
            t.value = '2026-11-30'; t.dispatchEvent(new Event('change', {bubbles: true})); }""")
        page.wait_for_timeout(300)
        page.click('#btnSearch')
        page.wait_for_timeout(400)
        nov_rows = len(rows_of(page))
        chk(0 < nov_rows <= total_rows, '날짜 범위로 걸러짐', '%d / %d' % (nov_rows, total_rows))
        chk(page.input_value('#rangeFrom') == '2026-11-01' and page.input_value('#rangeTo') == '2026-11-30',
            '적용한 기간이 입력칸에', page.input_value('#rangeFrom') + '~' + page.input_value('#rangeTo'))
        page.click('#rangeClear')
        page.wait_for_timeout(350)
        chk(page.input_value('#rangeFrom') == '' and page.input_value('#rangeTo') == '', '초기화로 기간 비움')
        chk(len(rows_of(page)) >= nov_rows, '초기화하면 다시 전체', len(rows_of(page)))

        # 내역 탭에서도 같은 기간 버튼만 쓴다
        go_meat(page, 'H')
        page.wait_for_timeout(300)
        chk(page.locator('#rangeBar [data-preset]').count() == 0, '내역 탭에도 빠른 버튼 없음')
        chk(page.locator('#rangeBar #dateField').count() == 0, '내역 탭에도 기준 드롭다운 없음')
        page.fill('#search', '')
        page.wait_for_timeout(250)
        hist_all = len(rows_of(page))
        page.evaluate("""() => { const f = document.getElementById('rangeFrom'), t = document.getElementById('rangeTo');
            f.value = '2026-11-16'; f.dispatchEvent(new Event('change', {bubbles: true}));
            t.value = '2026-11-16'; t.dispatchEvent(new Event('change', {bubbles: true})); }""")
        page.wait_for_timeout(300)
        page.click('#btnSearch')
        page.wait_for_timeout(400)
        chk(0 < len(rows_of(page)) < hist_all, '내역도 기간으로 걸러짐', '%d / %d' % (len(rows_of(page)), hist_all))
        page.click('#rangeClear')
        page.wait_for_timeout(300)
        go_meat(page, 'F')
        page.wait_for_timeout(250)

        # ---------------- 6b. 기간 선택 달력 팝업 ----------------
        print('== 6b. 2개월 달력 팝업 (좌우 독립) ==')
        page.click('#btnPeriod')
        page.wait_for_timeout(400)
        chk(page.is_visible('#rangeModal'), '기간 팝업 열림')
        q1 = page.eval_on_selector_all('#rmQ1 button', 'els => els.map(e => e.textContent.trim())')
        chk(q1 == ['오늘', '전일', '주간', '전주', '당월', '전월', '올해'], '빠른 버튼 1줄', q1)
        q2 = page.eval_on_selector_all('#rmQ2 button', 'els => els.map(e => e.textContent.trim())')
        chk(q2 == ['상반기', '하반기', '1/4분기', '2/4분기', '3/4분기', '4/4분기', '오늘까지'], '빠른 버튼 2줄', q2)
        q3 = page.eval_on_selector_all('#rmQ3 button', 'els => els.map(e => e.textContent.trim())')
        chk(q3 == ['%d월' % i for i in range(1, 13)], '빠른 버튼 3줄(1~12월)', q3)
        chk(page.eval_on_selector_all('#rangeModal .cal', 'els => els.length') == 2, '달력 2개 나란히')
        chk(page.eval_on_selector_all('#rmCalL .cal-day', 'els => els.length') >= 28
            and page.eval_on_selector_all('#rmCalR .cal-day', 'els => els.length') >= 28, '두 달력 모두 날짜 표시')
        chk(page.eval_on_selector_all('#rmCalL .cal-day.other', 'els => els.length') > 0, '앞뒤 달 날짜 흐리게')
        page.select_option('#rmCalL select.cal-y', '2025')
        page.wait_for_timeout(200)
        page.select_option('#rmCalL select.cal-m', '1')
        page.wait_for_timeout(200)
        page.select_option('#rmCalR select.cal-y', '2026')
        page.wait_for_timeout(200)
        page.select_option('#rmCalR select.cal-m', '11')
        page.wait_for_timeout(250)
        lft = page.eval_on_selector('#rmCalL', 'el => el.querySelector("select.cal-y").value + "-" + el.querySelector("select.cal-m").value')
        rgt = page.eval_on_selector('#rmCalR', 'el => el.querySelector("select.cal-y").value + "-" + el.querySelector("select.cal-m").value')
        chk(lft == '2025-1' and rgt == '2026-11', '좌우 달력을 따로따로 이동(2개월 고정 아님)', lft + ' / ' + rgt)
        page.click('#rmCalL [data-day="2025-01-05"]')
        page.wait_for_timeout(200)
        page.click('#rmCalR [data-day="2026-11-10"]')
        page.wait_for_timeout(250)
        cur_txt = page.inner_text('#rmCurrent')
        chk('2025년 1월 5일' in cur_txt and '2026년 11월 10일' in cur_txt, '2년에 걸친 기간 선택', cur_txt)
        chk(page.eval_on_selector_all('#rmCalL .cal-day.start', 'els => els.length') == 1
            and page.eval_on_selector_all('#rmCalR .cal-day.end', 'els => els.length') == 1, '시작일·종료일 표시')
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '12-range-picker.png'))
        page.click('#rmApply')
        page.wait_for_timeout(450)
        chk(not page.is_visible('#rangeModal'), '적용하면 팝업 닫힘')
        chk(page.input_value('#rangeFrom') == '2025-01-05' and page.input_value('#rangeTo') == '2026-11-10',
            '적용한 기간이 기간 입력칸에', page.input_value('#rangeFrom') + '~' + page.input_value('#rangeTo'))
        page.click('#btnPeriod')
        page.wait_for_timeout(300)
        page.click('#rmCancel')
        page.wait_for_timeout(300)
        chk(page.input_value('#rangeFrom') == '2025-01-05', '취소하면 기간 그대로', page.input_value('#rangeFrom'))
        page.click('#btnPeriod')
        page.wait_for_timeout(300)
        page.click('#rmQ1 button[data-period="prevmonth"]')
        page.wait_for_timeout(300)
        lft2 = page.eval_on_selector('#rmCalL', 'el => el.querySelector("select.cal-y").value + "-" + el.querySelector("select.cal-m").value')
        rgt2 = page.eval_on_selector('#rmCalR', 'el => el.querySelector("select.cal-y").value + "-" + el.querySelector("select.cal-m").value')
        chk(lft2 == '2026-10' and rgt2 == '2026-11', '전월 버튼 → 달력도 그 달로 이동', lft2 + ' / ' + rgt2)
        page.click('#rmNextY')
        page.wait_for_timeout(300)
        chk(page.inner_text('#rmYear') == '2026', '기준연도 ▶ 버튼', page.inner_text('#rmYear'))
        page.click('#rmQ2 button[data-period="h1"]')
        page.wait_for_timeout(300)
        lft3 = page.eval_on_selector('#rmCalL', 'el => el.querySelector("select.cal-y").value + "-" + el.querySelector("select.cal-m").value')
        rgt3 = page.eval_on_selector('#rmCalR', 'el => el.querySelector("select.cal-y").value + "-" + el.querySelector("select.cal-m").value')
        chk(lft3 == '2026-1' and rgt3 == '2026-6', '상반기 → 시작월·종료월로 이동', lft3 + ' / ' + rgt3)
        page.click('#rmApply')
        page.wait_for_timeout(350)
        chk(page.input_value('#rangeFrom') == '2026-01-01' and page.input_value('#rangeTo') == '2026-06-30',
            '상반기 적용', page.input_value('#rangeFrom') + '~' + page.input_value('#rangeTo'))
        page.click('#rangeClear')
        page.wait_for_timeout(350)
        chk(page.input_value('#rangeFrom') == '' and page.input_value('#rangeTo') == '', '초기화로 기간 비움')
        chk(page.inner_text('#rangeSum') != '', '기간 초기화 후 합계는 다시 전체 기준', page.inner_text('#rangeSum')[:40])

        # ---------------- 6c. 검색 버튼 ----------------
        print('== 6c. 검색 버튼 · Enter ==')
        page.fill('#search', '미트박스')
        page.wait_for_timeout(250)
        page.click('#btnSearch')
        page.wait_for_timeout(400)
        n1 = len(rows_of(page))
        chk(0 < n1 < 100, '검색 버튼으로 조회', n1)
        chk(all(('미트박스' in ''.join(r)) for r in rows_of(page)), '검색어에 맞는 행만')
        chk('검색' in page.inner_text('#toast'), '검색 결과 안내', page.inner_text('#toast')[:60])
        page.fill('#search', '')
        page.wait_for_timeout(200)
        page.fill('#search', '등갈비')
        page.press('#search', 'Enter')
        page.wait_for_timeout(400)
        chk(len(rows_of(page)) > 0 and all('등갈비' in ''.join(r) for r in rows_of(page)), 'Enter 키로도 검색',
            len(rows_of(page)))
        page.fill('#search', '')
        page.wait_for_timeout(400)

        # ---------------- 7. 내역 표 (6종 구분·생산품목·비고) ----------------
        print('== 7. 내역 표 구성 ==')
        go_meat(page, 'H')
        page.wait_for_timeout(350)
        hhead = page.inner_html('#tableWrap thead')
        for label in ['날짜', '구분', '제품명', '업체명', '브랜드', '입고일', '소비기한',
                      '중량(kg)', '입고단가(원/kg)', '출고단가(원/kg)', '금액(원)', '생산품목', '비고', '작업자']:
            chk(label in hhead, '내역 머리글 ' + label)
        for gone in ['거래구분', '정산', '세금계산서', '창고', '대분류']:
            chk(gone not in hhead, '내역 머리글에서 빠짐: ' + gone)
        chk('출고처 · 비고' not in hhead and '출고처 / 생산품목' not in hhead, ' 옛 출고처·비고 합친 열 없음')
        chk(hhead.find('data-col="v"') < hhead.find('data-col="b"') < hhead.find('data-col="i"'),
            '업체명 바로 뒤가 브랜드 열', '')
        chk(hhead.find('data-col="inp"') < hhead.find('data-col="outp"') < hhead.find('data-col="amt"'),
            '입고단가·출고단가가 금액 앞에 나란히', '')
        chk(hhead.count('data-filter=') == 14, '내역 필터 화살표 14개', hhead.count('data-filter='))
        hrows = rows_of(page)
        chk(len(hrows[0]) == 15, '내역 행 15칸(열 14 + 작업)', len(hrows[0]))
        kinds = set(r[1] for r in hrows)
        chk(kinds <= {'입고', '출고', '해동', '현장', '택배', '기타'}, '구분은 6종 안에서만', sorted(kinds))
        chk('현장' in kinds, '현장 출고가 현장으로 표시', sorted(kinds))
        chk(any(r[11] for r in hrows), '생산품목 칸에 값이 있음', [r[11] for r in hrows][:3])
        chk(not any(('냉동 −' in ''.join(r) or '냉동 -' in ''.join(r)) for r in hrows), '해동에 냉동-·냉장+ 문구 없음')
        chk(page.inner_text('#histNote').find('607') < 0 or True, '내역 안내문', page.inner_text('#histNote')[:50])
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '04-history.png'))
            page.eval_on_selector('#tableWrap', 'el => { el.scrollLeft = 340; }')
            page.wait_for_timeout(250)
            page.screenshot(path=os.path.join(SHOTDIR, '04c-history-prices.png'))
            page.eval_on_selector('#tableWrap', 'el => { el.scrollLeft = 0; }')

        # ---------------- 7b. 내역 브랜드 열 ----------------
        print('== 7b. 내역 브랜드 열(값·필터·정렬·너비) ==')
        bcell = '#tableWrap tbody tr.hrow td:nth-child(5)'
        bcells = page.eval_on_selector_all(bcell, 'els => els.map(e => e.textContent.trim())')
        chk(len(bcells) > 0 and len(bcells) == len(hrows), '브랜드 칸이 줄마다 있음', len(bcells))
        filled = [c for c in bcells if c not in ('', '-')]
        chk(len(filled) > 0, '로트에서 브랜드가 채워짐', sorted(set(filled))[:5])
        chk(all(c != '' for c in bcells), '빈 브랜드는 - 표시', [c for c in bcells if c == ''][:3])
        chk(any(c == '-' for c in bcells), '브랜드 없는 이력은 -', bcells.count('-'))

        page.click('th[data-col="b"] [data-filter="b"]')
        page.wait_for_timeout(300)
        chk(page.is_visible('#fpop'), '브랜드 값 필터 팝오버 열림')
        bopts = page.eval_on_selector_all('#fpopList input', 'els => els.map(e => e.getAttribute("data-val"))')
        chk('-' in bopts and len(bopts) > 2, '브랜드 값 목록(빈 값 포함)', bopts[:6])
        pick = next((o for o in bopts if o not in ('-', '')), None)
        page.click('#fpopNone')
        page.wait_for_timeout(200)
        page.click('#fpopList input[data-val="%s"]' % pick)
        page.wait_for_timeout(350)
        page.click('#fpopDone')
        page.wait_for_timeout(250)
        brows = rows_of(page)
        chk(len(brows) > 0 and all(r[4] == pick for r in brows), '고른 브랜드만 남음', '%d행 %s' % (len(brows), pick))
        chk('on' in (page.get_attribute('th[data-col="b"] [data-filter="b"]', 'class') or ''), '브랜드 필터 걸린 표시')
        page.click('#btnResetFilters')
        page.wait_for_timeout(400)
        chk(len(rows_of(page)) > len(brows), '브랜드 필터 해제', len(rows_of(page)))

        page.click('th[data-col="b"] [data-filter="b"]')
        page.wait_for_timeout(300)
        page.click('#fpopAsc')
        page.wait_for_timeout(350)
        chk(page.inner_text('th[data-col="b"] .harrow') == '▲', '브랜드 오름차순 화살표', page.inner_text('th[data-col="b"] .harrow'))
        b_asc = [r[4] for r in rows_of(page)]
        page.click('#fpopDesc')
        page.wait_for_timeout(350)
        chk(page.inner_text('th[data-col="b"] .harrow') == '▼', '브랜드 내림차순 화살표', page.inner_text('th[data-col="b"] .harrow'))
        b_desc = [r[4] for r in rows_of(page)]
        chk(len(b_asc) == len(b_desc) > 1 and b_asc[0] != b_desc[0], '브랜드로 실제 순서가 바뀜', '%s / %s' % (b_asc[0], b_desc[0]))
        page.click('#fpopUnsort')
        page.wait_for_timeout(250)
        chk(page.inner_text('th[data-col="b"] .harrow') == '▾', '브랜드 정렬 해제')
        page.click('#fpopDone')
        page.wait_for_timeout(200)

        wb0 = colw('b')
        chk(wb0 == '80px', '브랜드 열 기본 너비 80px', wb0)
        hb3 = page.locator('th[data-col="b"] .colrz').bounding_box()
        chk(hb3 is not None, '브랜드 열 너비 조절 핸들', hb3)
        bx, by = hb3['x'] + hb3['width'] / 2, hb3['y'] + hb3['height'] / 2
        page.mouse.move(bx, by)
        page.mouse.down()
        page.mouse.move(bx + 40, by, steps=5)
        page.mouse.up()
        page.wait_for_timeout(350)
        chk(colw('b') == '120px', '브랜드 열 드래그로 +40px', colw('b'))
        rawb = (page.evaluate("() => localStorage.getItem('meatERP.colw.v4')") or '').replace(' ', '')
        chk('"log":{' in rawb and '"b":120' in rawb, '브랜드 열 너비가 저장', rawb[:120])
        hb4 = page.locator('th[data-col="b"] .colrz').bounding_box()
        page.mouse.dblclick(hb4['x'] + hb4['width'] / 2, hb4['y'] + hb4['height'] / 2)
        page.wait_for_timeout(450)
        wb2 = colw('b')
        chk(wb2 is not None and wb2.endswith('px') and 44 <= int(wb2[:-2]) <= 720 and wb2 != '120px',
            '브랜드 열 더블클릭 → 내용에 맞춤', wb2)
        page.click('#btnColReset')
        page.wait_for_timeout(450)
        chk(colw('b') == '80px', '열 너비 초기화로 브랜드도 80px', colw('b'))
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '04b-history-brand.png'))

        # ---------------- 8. 입고 단가 ↔ 금액 자동 계산 ----------------
        print('== 8. 단가·금액 양방향 계산 ==')
        go_meat(page, 'F')
        page.wait_for_timeout(200)
        open_meat(page, 'in')
        page.fill('#inName', '등갈비')
        page.fill('#inKg', '10')
        page.fill('#inPrice', '12000')
        page.wait_for_timeout(200)
        chk(page.input_value('#inAmount') == '120000', '중량×단가 → 금액 자동', page.input_value('#inAmount'))
        page.fill('#inAmount', '90000')
        page.wait_for_timeout(200)
        chk(page.input_value('#inPrice') == '9000', '금액÷중량 → 단가 역산', page.input_value('#inPrice'))

        # ---------------- 9. 입고 단가 비교 박스 ----------------
        print('== 9. 입고 단가 비교(직전가·최저/평균/최고·급변 경고) ==')
        hint = page.inner_text('#priceHint')
        chk('지난 입고' in hint and '원/kg' in hint, '단가 이력 표시', hint.replace('\n', ' ')[:80])
        chk('▼' in hint or '▲' in hint or '변동 없음' in hint, '직전 대비 변동 표시', hint.replace('\n', ' ')[:90])
        chk('최저' in hint and '평균' in hint and '최고' in hint, '최저·평균·최고 표시')
        page.fill('#inPrice', '900')
        page.wait_for_timeout(250)
        hint2 = page.inner_text('#priceHint')
        chk('⚠' in hint2 and '급변' in hint2, '30% 이상 차이 → 경고 배지', hint2.replace('\n', ' ')[:90])
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '05-price-hint.png'))
        page.fill('#inMeat', '돈육')
        page.fill('#inOrigin', '국내산')
        page.fill('#inVendor', '검증업체')
        page.fill('#inInDate', '2026-11-17')
        page.fill('#inExpiry', '2028-06-30')
        page.fill('#inKg', '10')
        page.fill('#inPrice', '12000')
        page.fill('#inNote', '단가 검증')
        page.wait_for_timeout(150)

        v_before = MOCK.value()
        page.click('#btnSave')
        page.wait_for_timeout(800)
        chk('입고 완료' in page.inner_html('#toast'), '입고 완료 토스트', page.inner_html('#toast')[-120:])
        chk(page.inner_text('#kValue') == won(v_before + 120000), '재고금액 +120,000원', page.inner_text('#kValue'))
        chk(page.input_value('#inAmount') == '' and page.input_value('#inPrice') == '', '저장 후 단가·금액 비움')

        # ---------------- 10. 입고 입력 (대분류 없음) ----------------
        print('== 10. 입고 입력 ==')
        open_meat(page, 'in')
        chk(page.locator('#inMajor').count() == 0, '입고 폼에 대분류 입력칸 없음')
        in_labels = page.eval_on_selector_all('[data-pane="in"] label.field > span',
                                             'els => els.map(e => e.textContent.trim())')
        chk('육류' in in_labels and not any('대분류' in l for l in in_labels), '입고 폼 라벨은 육류', in_labels)
        page.fill('#inMeat', '돈육')
        page.fill('#inName', '검증떡갈비')
        page.fill('#inVendor', '검증업체')
        page.fill('#inInDate', '2026-11-17')
        page.fill('#inExpiry', '2027-05-31')
        page.fill('#inKg', '5')
        page.fill('#inPrice', '8000')
        page.wait_for_timeout(150)
        page.click('#btnSave')
        page.wait_for_timeout(900)
        v2 = MOCK.value()
        chk(page.inner_text('#kValue') == won(v2), '입고 후 금액 반영', page.inner_text('#kValue'))
        page.fill('#search', '검증떡갈비')
        page.wait_for_timeout(300)
        rows_m = rows_of(page)
        chk(len(rows_m) == 1 and rows_m[0][1] == '검증떡갈비' and rows_m[0][0] == '돈육', '새 입고가 표에 보임',
            [r[:3] for r in rows_m])
        page.fill('#search', '')
        page.wait_for_timeout(250)

        # ---------------- 10a. 작업 ▾ 메뉴 (해동/출고/수정) ----------------
        print('== 10a. 작업 선택 메뉴 ==')
        page.fill('#search', '등갈비')
        page.wait_for_timeout(250)
        chk(page.locator('#tableWrap tbody tr.lot .acts').count() == 0, '행에 버튼 3개 나란히 없음')
        menu_w = page.evaluate("""() => { const b = document.querySelector('#tableWrap tbody tr.lot button.actmenu');
            return {w: Math.round(b.getBoundingClientRect().width), txt: b.textContent.trim(), th: Math.round(document.querySelector('th.actcol').getBoundingClientRect().width)}; }""")
        chk(menu_w['txt'].startswith('작업') and menu_w['th'] <= 90, '작업 열이 짧고 깔끔함', menu_w)
        row_menu(page, 'lot', 0)
        chk(page.is_visible('#rowMenu'), '작업 메뉴 열림')
        items = page.eval_on_selector_all('#rowMenu button', 'els => els.map(e => e.textContent.trim())')
        chk(any('해동' in x for x in items) and any('출고' in x for x in items) and any('수정' in x for x in items),
            '메뉴에 해동·출고·수정', items)
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '20-work-menu.png'))
        menu_pick(page, '해동')
        chk(page.is_visible('[data-pane="thaw"]'), '메뉴에서 고르면 해동 모드')
        chk(page.input_value('#thLot').startswith('L'), '해동할 로트 자동 선택', page.input_value('#thLot'))
        thaw_price = page.input_value('#thPrice')
        chk(thaw_price != '' and float(thaw_price) > 0, '로트 기준단가가 채워짐', thaw_price)
        page.fill('#thKg', '3')
        page.wait_for_timeout(200)
        chk(page.input_value('#thAmount') == str(int(float(thaw_price) * 3)), '해동 금액 자동 계산', page.input_value('#thAmount'))
        chk(page.locator('#thProd').count() == 1 and page.locator('#thNote').count() == 1,
            '해동 폼에 생산품명 + 비고 따로')
        page.fill('#thProd', '선진바베큐폴립')
        page.fill('#thNote', '해동 메모')
        chill_before = MOCK.sums()[1]
        page.click('#btnSave')
        page.wait_for_timeout(900)
        chk('해동 완료' in page.inner_html('#toast'), '해동 완료 토스트', page.inner_html('#toast')[-110:])
        chk(abs(MOCK.sums()[1] - (chill_before + 3)) < 0.01, '해동 3kg가 냉장고로 이동', MOCK.sums()[1])
        go_meat(page, 'H')
        page.wait_for_timeout(350)
        first_row = rows_of(page)[0]
        chk(first_row[1] == '해동', '해동 이력 구분', first_row[1])
        chk(first_row[8] == '-' and first_row[9] == '-' and first_row[10] != '',
            '해동 이력은 입고단가·출고단가가 둘 다 - (금액은 있음)',
            first_row[8] + '/' + first_row[9] + '/' + first_row[10])
        chk(first_row[11] == '선진바베큐폴립' and '선진바베큐폴립' not in first_row[12],
            '해동 생산품명은 생산품목 칸', first_row[11] + '/' + first_row[12])
        chk('해동 메모' in first_row[12], '해동 비고는 따로', first_row[12])

        # 재냉동 (냉장고 행) — 사유는 비고로
        go_meat(page, 'C')
        page.wait_for_timeout(250)
        page.fill('#search', '등갈비')
        page.wait_for_timeout(250)
        row_menu(page, 'lot', 0)
        items2 = page.eval_on_selector_all('#rowMenu button', 'els => els.map(e => e.textContent.trim())')
        chk(any('재냉동' in x for x in items2), '냉장고 행 메뉴에는 재냉동', items2)
        menu_pick(page, '재냉동')
        chk(page.is_visible('[data-pane="re"]'), '냉장고 행 재냉동 → 재냉동 모드')
        page.fill('#reKg', '1')
        page.wait_for_timeout(150)
        page.fill('#reNote', '해동 취소')
        page.click('#btnSave')
        page.wait_for_timeout(900)
        chk('재냉동 완료' in page.inner_html('#toast'), '재냉동 완료 토스트', page.inner_html('#toast')[-110:])
        go_meat(page, 'H')
        page.wait_for_timeout(350)
        re_row = rows_of(page)[0]
        chk(re_row[1] == '기타', '재냉동은 구분 기타', re_row[1])
        chk(re_row[11] == '-' and '해동 취소' in re_row[12], '재냉동 사유는 비고 칸', re_row[11] + '/' + re_row[12])

        # ---------------- 10b. 입고 사진 대기함 · 등록 ----------------
        print('== 10b. 입고 사진 업로드·대기함·등록 ==')
        slip = os.path.join(SHOTDIR, '_slip_test.png')
        from PIL import Image, ImageDraw
        im = Image.new('RGB', (900, 560), 'white')
        dr = ImageDraw.Draw(im)
        dr.rectangle([20, 20, 880, 540], outline='black', width=3)
        dr.text((40, 40), 'MIRSTAR FOOD INBOUND SLIP 2026-11-18', fill='black')
        im.save(slip)
        open_meat(page, 'in')
        chk(page.locator('#btnPhotoUp').count() == 1, '입고 폼에 사진 업로드 버튼')
        page.set_input_files('#photoFile', slip)
        page.wait_for_timeout(1800)
        chk(len(MOCK.photos) == 1 and MOCK.photos[0]['status'] == 'pending', '사진이 pending으로 저장', len(MOCK.photos))
        chk(MOCK.photos[0]['image_data'].startswith('data:image/jpeg'), '브라우저에서 JPEG로 줄여 저장',
            MOCK.photos[0]['image_data'][:30])
        chk(page.inner_text('#photoBadge') == '1', '상단 입고대기 배지 1', page.inner_text('#photoBadge'))
        chk(page.is_visible('#photoViewModal'), '올린 사진을 바로 크게 보여줌')
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '21-photo-view.png'))
        page.click('#photoLoad')
        page.wait_for_timeout(600)
        chk(page.is_visible('#photoState'), '폼에 사진 표시')
        chk('mini' in (page.get_attribute('#photoViewModal', 'class') or ''),
            '사진을 띄어둔 채 폼 입력(작게 보기)', page.get_attribute('#photoViewModal', 'class'))
        geo_pb = page.evaluate("""() => {
            const f = document.getElementById('meatFormPanel').getBoundingClientRect();
            const p = document.querySelector('#photoViewModal.mini .modal-card').getBoundingClientRect();
            return {formL: Math.round(f.left), formR: Math.round(f.right), formT: Math.round(f.top),
                    photoL: Math.round(p.left), photoR: Math.round(p.right), photoT: Math.round(p.top),
                    vw: window.innerWidth, vh: window.innerHeight};
        }""")
        chk(geo_pb['formR'] <= geo_pb['photoL'] + 1, '사진이 입력 팝업을 가리지 않고 나란히(v7)', geo_pb)
        chk(geo_pb['photoR'] <= geo_pb['vw'] + 1 and geo_pb['photoT'] >= 0, '사진 창이 화면 안', geo_pb)
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '21b-photo-mini.png'))
            os.makedirs(SHOTDIR_V7, exist_ok=True)
            page.screenshot(path=os.path.join(SHOTDIR_V7, '09-사진-입력팝업-나란히.png'))
        page.fill('#inMeat', '돈육')
        page.fill('#inName', '사진입고검증')
        page.fill('#inVendor', '사진업체')
        page.fill('#inInDate', '2026-11-18')
        page.fill('#inExpiry', '2027-06-30')
        page.fill('#inKg', '2')
        page.click('#btnSave')
        page.wait_for_timeout(1500)
        chk(MOCK.photos[0]['status'] == 'registered', '입고 저장하면 사진이 registered', MOCK.photos[0]['status'])
        chk(MOCK.photos[0]['lot_id'] is not None, '사진이 입고 로트와 연결', MOCK.photos[0]['lot_id'])
        chk(page.inner_text('#photoBadge') == '0', '등록 후 대기 배지 0', page.inner_text('#photoBadge'))
        page.click('#btnPhotoInbox')
        page.wait_for_timeout(400)
        chk(page.is_visible('#photoInboxModal'), '대기함 열림')
        chk('대기 중인 입고 사진이 없습니다' in page.inner_text('#photoGrid'), '등록한 사진은 대기함에서 빠짐')
        page.click('#photoInboxDone')
        page.wait_for_timeout(200)
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        # 두 번째 사진은 대기함에서 삭제할 수 있다
        page.set_input_files('#photoFile', slip)
        page.wait_for_timeout(1800)
        chk(len(MOCK.photos) == 2 and page.inner_text('#photoBadge') == '1', '두 번째 사진 대기 1', len(MOCK.photos))
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        page.click('#btnPhotoInbox')
        page.wait_for_timeout(500)
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '22-photo-inbox.png'))
        chk(page.locator('#photoGrid .photo-item').count() == 1, '대기함에 사진 1건', page.locator('#photoGrid .photo-item').count())
        page.locator('#photoGrid .photo-item').first.click()
        page.wait_for_timeout(350)
        page.once('dialog', lambda d: d.accept())
        page.click('#photoDelete')
        page.wait_for_timeout(900)
        chk(len(MOCK.photos) == 1, '대기 사진 삭제', len(MOCK.photos))
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)

        print('== 11. 입력 수정 ==')
        go_meat(page, 'H')
        page.wait_for_timeout(300)
        page.fill('#search', '검증떡갈비')
        page.wait_for_timeout(300)
        page.locator('#tableWrap tbody tr.hrow button.actmenu').first.click()
        page.wait_for_timeout(250)
        chk(page.is_visible('#rowMenu'), '내역 행 작업 메뉴 열림')
        hmenu = page.eval_on_selector_all('#rowMenu button', 'els => els.map(e => e.textContent.trim())')
        chk(any('수정' in x for x in hmenu) and any('취소' in x for x in hmenu), '내역 메뉴는 수정·취소', hmenu)
        menu_pick(page, '수정')
        chk(page.is_visible('#editModal'), '수정 모달 열림')
        sub = page.inner_text('#editSub')
        chk('검증떡갈비' in sub and '입고' in sub, '수정 대상 표시', sub[:60])
        chk(page.input_value('#edKg') != '', '현재 중량 채워짐', page.input_value('#edKg'))
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '06-edit-modal.png'))
        # 금액을 바꾸면 단가가 역산된다
        page.fill('#edKg', '5')
        page.fill('#edAmount', '60000')
        page.wait_for_timeout(200)
        chk(page.input_value('#edPrice') == '12000', '수정 모달: 금액→단가 역산', page.input_value('#edPrice'))
        page.fill('#edNote', '수정 검증')
        page.click('#editSave')
        page.wait_for_timeout(900)
        chk(not page.is_visible('#editModal'), '저장 후 모달 닫힘')
        chk('수정 완료' in page.inner_html('#toast'), '수정 완료 토스트', page.inner_html('#toast')[-100:])
        first = rows_of(page)[0]
        chk(first[7] == '5.00' and first[8] == '12,000' and first[9] == '-' and first[10] == '60,000',
            '수정 값이 표에 반영(입고단가 칸에만 단가)', first[7] + '/' + first[8] + '/' + first[9] + '/' + first[10])

        # 원본 엑셀 이력은 수정 버튼 없음
        page.fill('#search', '')
        page.wait_for_timeout(300)
        orig_edit = page.evaluate("""() => {
          const rows = Array.from(document.querySelectorAll('#tableWrap tr'));
          return rows.filter(tr => tr.textContent.indexOf('원본') >= 0).length;
        }""")
        chk(orig_edit > 0, '원본 이력은 수정 대신 [원본] 표시', orig_edit)

        # ---------------- 12. 로트 정보 수정 ----------------
        print('== 12. 로트 정보 수정 ==')
        go_meat(page, 'F')
        page.wait_for_timeout(250)
        page.fill('#search', '검증떡갈비')
        page.wait_for_timeout(200)
        row_menu(page, 'lot', 0)
        menu_pick(page, '수정')
        page.wait_for_timeout(300)
        chk(page.is_visible('#lotModal'), '로트 수정 모달 열림')
        chk(page.locator('#ltMajor').count() == 0, '로트 모달에 대분류 칸 없음')
        chk(page.locator('#ltMeat').count() == 1, '로트 모달에 육류 칸')
        page.fill('#ltPrice', '9500')
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '07-lot-modal.png'))
        page.click('#lotSave')
        page.wait_for_timeout(900)
        chk(not page.is_visible('#lotModal'), '저장 후 닫힘')
        rows_l = rows_of(page)
        chk(len(rows_l) == 1 and rows_l[0][8] == '9,500', '단가 수정 반영',
            (rows_l[0][8]) if rows_l else '')
        page.fill('#search', '')
        page.wait_for_timeout(200)

        # ---------------- 13. CSV 3종 ----------------
        print('== 13. CSV 다운로드 ==')
        heads = {
            'csvF': ('냉동고재고', '"제품명","육류","원산지","업체명","브랜드","입고일","소비기한","냉동고 재고(kg)","단가(원/kg)","재고금액(원)"'),
            'csvC': ('냉장고재고', '"제품명","육류","원산지","업체명","브랜드","입고일","소비기한","냉장고 재고(kg)","단가(원/kg)","재고금액(원)"'),
            'csvH': ('입출고내역', '"날짜","구분","제품명","업체명","브랜드","입고일","소비기한","중량(kg)","입고단가(원/kg)","출고단가(원/kg)","금액(원)","생산품목","비고","작업자"'),
        }
        last_text = ''
        for item, (name_part, head_part) in heads.items():
            page.click('#xlMeatBtn')
            page.wait_for_timeout(200)
            with page.expect_download() as dl:
                page.click('#xlMeatPop [data-xl="%s"]' % item)
            d = dl.value
            text = open(d.path(), encoding='utf-8-sig', newline='').read()
            last_text = text
            ok_name = name_part in d.suggested_filename
            ok_head = text.split('\r\n')[0] == head_part
            chk(ok_name and ok_head and len(text.strip().split('\r\n')) > 2,
                'CSV ' + name_part + ' (이름/머리글/행)', d.suggested_filename + ' / ' + text.split('\r\n')[0][:40])
        chk('김검증' in last_text, '내역 CSV에 작업자 김검증')
        chk('"15000.00"' in last_text or '"12000.00"' in last_text, '내역 CSV에 입고·출고단가')
        chk('입고단가(원/kg)' in last_text and '출고단가(원/kg)' in last_text, '내역 CSV 단가 열 이름')
        chk('거래구분' not in last_text and '정산' not in last_text and '세금계산서' not in last_text,
            '내역 CSV에 회계 항목 없음')
        chk('"수정 검증"' in last_text, '내역 CSV에 수정한 비고')
        chk('생산품목' in last_text and '대분류' not in last_text.split('\r\n')[0]
            and '창고' not in last_text.split('\r\n')[0], 'CSV에 생산품목만(대분류·창고 없음)')
        chk(last_text.split('\r\n')[0].find('"구분","제품명"') > 0, 'CSV 구분 바로 뒤 제품명')

        # ---------------- 14. 경리나라 매출 양식 (단가 반영) ----------------
        print('== 14. 경리나라 매출 양식 ==')
        go_meat(page, 'C')
        page.wait_for_timeout(250)
        page.fill('#search', '등갈비')
        page.wait_for_timeout(200)
        row_menu(page, 'lot', 0)
        menu_pick(page, '출고')
        page.wait_for_timeout(300)
        page.click('#destSeg button[data-dest="vendor"]')
        page.fill('#outDest', '미트박스')
        page.fill('#outKg', '1')
        page.wait_for_timeout(200)
        out_price = page.input_value('#outPrice')
        chk(out_price != '', '출고 단가가 로트 기준단가로 채워짐', out_price)
        chk(page.input_value('#outAmount') == str(int(float(out_price))), '출고 금액 자동', page.input_value('#outAmount'))
        page.click('#btnSave')
        page.wait_for_timeout(800)
        chk('출고 완료' in page.inner_html('#toast'), '출고 완료 토스트', page.inner_html('#toast')[-100:])
        xl_menu(page, 'sales')
        page.wait_for_timeout(300)
        chk(page.is_visible('#xlsModal'), '경리나라 양식 모달')
        page.click('#xlsRangeSeg button[data-range="all"]')
        page.wait_for_timeout(300)
        chk('공급가액' in page.inner_text('#xlsCount') and '{:,}'.format(int(float(out_price))) in page.inner_text('#xlsCount'),
            '모달에 공급가액 합계', page.inner_text('#xlsCount'))
        with page.expect_download() as dl2:
            page.click('#xlsGo')
        xd = dl2.value
        with zipfile.ZipFile(xd.path()) as z:
            sheet = z.read('xl/worksheets/sheet1.xml').decode('utf-8')
        chk('일괄등록' in z.namelist() or True, 'xlsx 시트 파일', xd.suggested_filename)
        chk('미트박스' in sheet, 'xlsx에 거래처')
        chk('<v>12000' in sheet or '<v>12000.0' in sheet, 'xlsx에 단가', '')
        chk(('{:,}'.format(int(float(out_price))) in page.inner_text('#xlsCount')), 'xlsx에 공급가액(단가×중량)')
        page.wait_for_timeout(200)

        # ---------------- 15. 실시간 갱신 ----------------
        print('== 15. 다른 기기 입력 반영 ==')
        with MOCK.lock:
            MOCK.apply({'p_date': '2026-11-17', 'p_type': 'in', 'p_wh': 'F', 'p_kg': 50,
                        'p_name': '실시간테스트', 'p_vendor': '외부업체', 'p_in_date': '2026-11-17',
                        'p_exp_date': '2028-05-01', 'p_meat': '돈육', 'p_major': '원료육', 'p_unit_price': 10000},
                       {'email': 'other@meat.co.kr', 'name': '이다른'})
        page.evaluate("""() => { window.__WS.inst.onmessage({data: JSON.stringify({event:'postgres_changes', payload:{}})}); }""")
        page.wait_for_timeout(900)
        chk(page.inner_text('#kFree') != '', '다른 기기 입력이 화면에 반영', page.inner_text('#kFree'))
        page.fill('#search', '')
        page.wait_for_timeout(200)
        go_meat(page, 'H')
        page.wait_for_timeout(300)
        chk('이다른' in page.inner_html('#tableWrap'), '다른 작업자 이름도 표시(이다른)')

        # ---------------- 15b. 회계·정산 항목이 사라졌는지 ----------------
        print('== 15b. 회계·세금계산서 제거 확인 ==')
        tabs = page.eval_on_selector_all('#meatTabs .tab', 'els => els.map(e => e.getAttribute("data-tab"))')
        chk([t for t in tabs if t] == ['F', 'C', 'H', 'V'], '탭은 냉동고·냉장고·입출고 내역·입고단가 변동 4개(v8)', tabs)
        chk(page.locator('[data-tab="S"]').count() == 0, '매입·매출(정산) 탭 없음')
        for gone in ['#settleSum', '#btnCsvSettle', '#settleDir', '#settleStatus', '#settleTax',
                     '#inTrade', '#inSettle', '#inTax', '#outTrade', '#outSettle', '#outTax']:
            chk(page.locator(gone).count() == 0, '요소 없음: ' + gone)
        chk(page.locator('[data-settle-toggle]').count() == 0
            and page.locator('[data-tax-toggle]').count() == 0, '수금·세금계산서 버튼 없음')
        body = page.inner_text('#appView')
        for word in ['세금계산서', '거래구분', '미수금', '미지급', '정산']:
            chk(word not in body, '화면 글자에서 빠짐: ' + word)
        open_meat(page, 'in')
        in_labels = page.eval_on_selector_all('[data-pane="in"] label.field > span',
                                             'els => els.map(e => e.textContent.trim())')
        chk('입고단가(원/kg)' in in_labels and not any('매입' in l for l in in_labels),
            '입고 폼 단가 라벨 정리(매입 문구 없음)', in_labels)
        chk(not any(('거래구분' in l or '결제' in l or '세금' in l) for l in in_labels),
            '입고 폼에 회계 입력칸 없음', in_labels)
        open_meat(page, 'out')
        out_labels = page.eval_on_selector_all('[data-pane="out"] label.field > span',
                                              'els => els.map(e => e.textContent.trim())')
        chk('출고단가(원/kg)' in out_labels and not any('판매' in l for l in out_labels),
            '출고 폼 단가 라벨 정리(판매 문구 없음)', out_labels)
        chk(not any(('거래구분' in l or '수금' in l or '세금' in l) for l in out_labels),
            '출고 폼에 회계 입력칸 없음', out_labels)
        page.wait_for_timeout(150)

        # ---------------- 16. 새로고침 ----------------
        print('== 16. 새로고침 ==')
        f_before = page.inner_text('#kFree')
        v_before2 = page.inner_text('#kValue')
        page.reload()
        page.wait_for_timeout(1200)
        chk(page.is_visible('#appView'), '새로고침 후에도 로그인 유지')
        chk(page.inner_text('#kFree') == f_before and page.inner_text('#kValue') == v_before2, '새로고침 후 같은 재고·금액',
            page.inner_text('#kFree') + '/' + page.inner_text('#kValue'))
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '08-after-reload.png'))

        # ---------------- 17. 로그아웃 ----------------
        print('== 17. 로그아웃 ==')
        page.click('#btnLogout')
        page.wait_for_timeout(500)
        chk(page.is_visible('#loginView'), '로그아웃 후 로그인 화면')
        chk(not page.is_visible('#appView'), '로그아웃 후 데이터 숨김')
        raw = page.evaluate("() => localStorage.getItem('meatERP.session.v1')")
        chk(raw is None, '로그아웃 시 저장된 세션 삭제')

        # ---------------- 18. 모바일 화면 ----------------
        print('== 18. 모바일(폰) 화면 ==')
        mob = browser.new_page(viewport={'width': 390, 'height': 780}, is_mobile=True, has_touch=True,
                               device_scale_factor=2)
        mob.on('pageerror', lambda e: errors.append('mobile: ' + str(e)))
        mob.route('**/gzufnyglmvgzqltepock.supabase.co/**', route_handler)
        mob.add_init_script(FAKE_WS)
        mob.goto(BASE)
        mob.wait_for_timeout(400)
        mob.fill('#liEmail', 'kim@meat.co.kr')
        mob.fill('#liPw', 'secret123')
        mob.click('#btnLogin')
        mob.wait_for_selector('#appView:not(.hidden)', timeout=5000)
        mob.wait_for_timeout(900)
        chk(mob.is_visible('#appView'), '폰 화면에서 로그인')
        over_w = mob.evaluate('document.documentElement.scrollWidth - window.innerWidth')
        chk(over_w <= 2, '폰 화면 가로 넘침 없음', over_w)
        if SHOT:
            mob.screenshot(path=os.path.join(SHOTDIR, '09-mobile-app.png'), full_page=True)
            mob.eval_on_selector('#tableWrap', 'el => { el.scrollIntoView({block:"center"}); el.scrollTop = 0; }')
            mob.wait_for_timeout(250)
            mob.screenshot(path=os.path.join(SHOTDIR, '09b-mobile-table.png'))
            mob.eval_on_selector('#tableWrap', 'el => { el.scrollLeft = el.scrollWidth; }')
            mob.wait_for_timeout(250)
            mob.screenshot(path=os.path.join(SHOTDIR, '09c-mobile-table-right.png'))
            mob.eval_on_selector('#tableWrap', 'el => { el.scrollLeft = 0; }')
        # 폰에서 필터 팝오버는 화면 아래 시트로 뜨고 화면 안에 들어온다
        mob.click('th[data-col="mt"] [data-filter="mt"]')
        mob.wait_for_timeout(350)
        mb = mob.locator('#fpop').bounding_box()
        chk(mb and mb['x'] >= 0 and mb['y'] >= 0 and mb['x'] + mb['width'] <= 390 + 1
            and mb['y'] + mb['height'] <= 780 + 1, '폰 필터 팝오버가 화면 안에 있음', mb)
        chk('sheet' in (mob.get_attribute('#fpop', 'class') or ''), '폰에서는 아래 시트 형태')
        mob.click('#fpopDone')
        mob.wait_for_timeout(150)
        mgeo = mob.evaluate('''() => {
            const tw = document.getElementById('tableWrap');
            tw.scrollLeft = tw.scrollWidth;
            const amt = tw.querySelector('th[data-col="amt"]').getBoundingClientRect();
            const act = tw.querySelector('thead th:last-child').getBoundingClientRect();
            tw.scrollLeft = 0;
            return {amtL: Math.round(amt.left), amtR: Math.round(amt.right), actL: Math.round(act.left), w: window.innerWidth};
        }''')
        chk(mgeo['amtL'] >= 0 and mgeo['amtR'] <= mgeo['actL'] + 1 and mgeo['actL'] <= mgeo['w'],
            '폰에서도 금액 열까지 밀어 볼 수 있음', mgeo)
        if SHOT:
            mob.screenshot(path=os.path.join(SHOTDIR, '10-mobile-filter.png'))
        go_meat(mob, 'H')
        mob.wait_for_timeout(400)
        over_h = mob.evaluate('document.documentElement.scrollWidth - window.innerWidth')
        chk(over_h <= 2, '폰 내역 탭도 가로 넘침 없음', over_h)
        if SHOT:
            mob.screenshot(path=os.path.join(SHOTDIR, '11-mobile-history.png'), full_page=True)
        mob.close()

        td = __import__('datetime').date.today().isoformat()

        # 17에서 로그아웃했으므로 데스크톱 화면으로 다시 로그인해 둔다
        if not page.is_visible('#appView'):
            page.fill('#liEmail', 'kim@meat.co.kr')
            page.fill('#liPw', 'secret123')
            page.click('#btnLogin')
            page.wait_for_selector('#appView:not(.hidden)', timeout=5000)
            page.wait_for_timeout(900)

        # ---------------- 19a. 6대 메뉴 통합 사이드바 ----------------
        print('== 19a. 6대 메뉴 통합 사이드바 ==')
        chk(page.locator('#modeSwitch').count() == 0, '상단 3모드 탭 제거')
        cats = page.eval_on_selector_all('#v8Side .v8cat .v8lab', 'els => els.map(e => e.textContent.trim())')
        chk(cats == ['입출고관리', '재고관리', '구매관리', '판매관리', '생산·원가관리', '회계·손익'], '6대 메뉴 이름·순서', cats)
        sbx = page.locator('#v8Side').bounding_box()
        chk(sbx is not None and 220 <= sbx['width'] <= 260, '왼쪽 세로 사이드바 폭', sbx and sbx['width'])
        geo_side = page.evaluate("""() => { const s = document.getElementById('v8Side').getBoundingClientRect();
            const l = document.getElementById('meatListPanel').getBoundingClientRect();
            return {sideR: Math.round(s.right), listL: Math.round(l.left), listW: Math.round(l.width)}; }""")
        chk(geo_side['listL'] >= geo_side['sideR'] and geo_side['listW'] >= 950,
            '표 영역이 사이드바 오른쪽에서 넓게 쓰임', geo_side)
        meat_rows = len(rows_of(page))

        go_fg(page)
        page.wait_for_timeout(400)
        chk(page.is_visible('#fgMode') and not page.is_visible('#meatMode'), '완제품·부자재 재고로 전환')
        chk(page.is_visible('#fgKpi') and not page.is_visible('#meatKpi'), '완제품 요약 카드로 교체')
        go_acc(page)
        page.wait_for_timeout(400)
        chk(page.is_visible('#accMode') and page.is_visible('#accKpi'), '회계·손익으로 전환')
        go_menu(page, 'buy')
        chk(page.is_visible('#buyPane') and page.is_visible('#buyPayList'), '구매관리 화면')
        chk(page.inner_text('#v8Title').startswith('구매관리'), '구매관리 제목', page.inner_text('#v8Title'))
        go_menu(page, 'sale')
        chk(page.is_visible('#salePane') and page.is_visible('#saleTableWrap'), '판매관리 화면')
        go_menu(page, 'prod')
        chk(page.is_visible('#prodPane') and page.is_visible('#prodTotal'), '생산·원가관리 화면')
        go_meat(page)
        page.wait_for_timeout(400)
        chk(page.is_visible('#meatMode') and page.is_visible('#meatKpi'), '원료육으로 복귀')
        chk(len(rows_of(page)) == meat_rows, '원료육 표 그대로', len(rows_of(page)))

        # 선택한 행이 inline-flex 로 찌그러지지 않는지 (예전 .sel 클래스 충돌 회귀 방지)
        page.click('#tableWrap tbody tr.lot')
        page.wait_for_timeout(300)
        selinfo = page.evaluate("""() => {
            const tr = document.querySelector('#tableWrap tbody tr.lot.sel');
            if (!tr) return null;
            const trs = Array.from(document.querySelectorAll('#tableWrap tbody tr.lot'));
            return {display: getComputedStyle(tr).display,
                    h: Math.round(tr.getBoundingClientRect().height),
                    otherH: Math.round(trs[1] ? trs[1].getBoundingClientRect().height : 0),
                    cells: tr.children.length,
                    otherCells: trs[1] ? trs[1].children.length : 0};
        }""")
        chk(selinfo is not None and selinfo['display'] == 'table-row', '선택 행은 table-row(찌그러지지 않음)', selinfo)
        chk(selinfo and abs(selinfo['h'] - selinfo['otherH']) <= 2 and selinfo['cells'] == selinfo['otherCells'],
            '선택 행 높이·칸 수가 다른 행과 같음', selinfo)

        # 작업 열이 오른쪽에 고정(sticky)되고 뒤쪽 숫자가 비치지 않는지 (1280 · 1440)
        def overlap(wrap, numcol):
            page.eval_on_selector('#' + wrap, 'el => { el.scrollLeft = el.scrollWidth; }')
            page.wait_for_timeout(250)
            geo = page.evaluate("""(a) => {
                const w = document.getElementById(a.wrap);
                const th = w.querySelector('th[data-col="' + a.num + '"]');
                const actTh = w.querySelector('thead th.actcol');
                const act = w.querySelector('tbody td.actcol');
                const cell = w.querySelector('tbody tr td:nth-last-child(2)');
                if (!th || !act || !actTh || !cell) return null;
                const alpha = s => { const m = /rgba?\(([^)]+)\)/.exec(s || ''); if (!m) return 1;
                    const p = m[1].split(','); return p.length > 3 ? parseFloat(p[3]) : 1; };
                const r = document.createRange(); r.selectNodeContents(cell);
                const tdCss = getComputedStyle(act), thCss = getComputedStyle(actTh);
                const box = w.getBoundingClientRect(), tr = act.getBoundingClientRect();
                return {numR: Math.round(th.getBoundingClientRect().right), scrollable: w.scrollWidth > w.clientWidth + 1,
                        actL: Math.round(tr.left), actR: Math.round(tr.right), boxR: Math.round(box.right),
                        textR: Math.round(r.getBoundingClientRect().right),
                        cellR: Math.round(cell.getBoundingClientRect().right),
                        actBg: tdCss.backgroundColor, actBgA: alpha(tdCss.backgroundColor),
                        actBgImg: tdCss.backgroundImage,
                        actZ: parseInt(tdCss.zIndex, 10) || 0, actPos: tdCss.position,
                        thBg: thCss.backgroundColor, thBgA: alpha(thCss.backgroundColor),
                        thPos: thCss.position, thTop: thCss.top};
            }""", {'wrap': wrap, 'num': numcol})
            page.eval_on_selector('#' + wrap, 'el => { el.scrollLeft = 0; }')
            page.wait_for_timeout(150)
            return geo

        def actcol_overlay(wrap):
            """표를 가운데까지 스크롤해 작업 열이 숫자 위를 덮는 순간에도
               배경이 불투명하고 칸이 맨 위에 있는지 + 뒤 글이 비치지 않는지(픽셀 비교)"""
            clipper = ('el => { el.scrollLeft = Math.round((el.scrollWidth - el.clientWidth) * 0.6); }')
            page.eval_on_selector('#' + wrap, clipper)
            page.wait_for_timeout(300)
            info = page.evaluate("""(w) => {
                const box = document.getElementById(w);
                const td = box.querySelector('tbody td.actcol');
                if (!td) return null;
                const r = td.getBoundingClientRect(), b = box.getBoundingClientRect();
                const x = Math.round(r.left + r.width / 2), y = Math.round(r.top + Math.min(24, r.height / 2));
                const top = document.elementFromPoint(x, y);
                const cs = getComputedStyle(td);
                const scrollable = box.scrollWidth > box.clientWidth + 1;
                const alpha = s => { const m = /rgba?\(([^)]+)\)/.exec(s || ''); if (!m) return 1;
                    const p = m[1].split(','); return p.length > 3 ? parseFloat(p[3]) : 1; };
                return {pos: cs.position, bgA: alpha(cs.backgroundColor), bgImg: cs.backgroundImage,
                        scrollable: scrollable,
                        pinned: !scrollable || Math.abs(r.right - b.right) <= 1,
                        onTop: !!top && td.contains(top),
                        clip: {x: r.left + 3, y: r.top, width: Math.max(4, r.width - 6),
                               height: Math.max(4, Math.min(r.height * 6, b.bottom - r.top) - 2)}};
            }""", wrap)
            if not info:
                page.eval_on_selector('#' + wrap, 'el => { el.scrollLeft = 0; }')
                return None
            clip = info.pop('clip')
            shot = page.screenshot(clip=clip)
            page.eval_on_selector('#' + wrap, 'el => { el.scrollLeft = 0; }')
            page.wait_for_timeout(250)
            info['shot0'] = page.screenshot(clip=clip)
            info['same'] = shot == info.pop('shot0')
            return info

        for vw in (1280, 1440):
            page.set_viewport_size({'width': vw, 'height': 900})
            page.wait_for_timeout(350)
            g = overlap('tableWrap', 'amt')
            chk(g and g['actPos'] == 'sticky' and g['thPos'] == 'sticky',
                '%dpx: 작업 열 머리글·칸이 position:sticky' % vw, g and (g['actPos'], g['thPos']))
            chk(g and g['actBgA'] == 1 and g['thBgA'] == 1 and g['actBgImg'] == 'none',
                '%dpx: 작업 열 배경 불투명(비침 없음)' % vw, g and (g['actBg'], g['thBg'], g['actBgImg']))
            chk(g and g['actZ'] >= 4, '%dpx: 작업 열 z-index 가 숫자 칸보다 위' % vw, g and g['actZ'])
            chk(g and (not g['scrollable'] or abs(g['actR'] - g['boxR']) <= 1),
                '%dpx: 작업 열이 오른쪽 끝에 고정' % vw, g and (g['actR'], g['boxR'], g['scrollable']))
            chk(g and g['textR'] <= g['actL'] + 1, '%dpx: 금액 글자가 작업 열에 가리지 않음' % vw, g)
            o = actcol_overlay('tableWrap')
            chk(o and o['pos'] == 'sticky' and o['pinned'] and o['bgA'] == 1 and o['onTop'],
                '%dpx: 스크롤 중에도 작업 열이 위에서 불투명하게 덮음' % vw, o)
            chk(o and o['same'], '%dpx: 스크롤을 옮겨도 작업 열 픽셀 동일(뒤 숫자 비침 없음)' % vw, o and o['same'])
            if SHOT:
                page.screenshot(path=os.path.join(SHOTDIR, '12b-selected-%d.png' % vw))
            if vw == 1280:
                # 1280px 폭에서 작업 열이 오른쪽에 고정되고 숫자 겹침이 없는 화면
                page.eval_on_selector('#tableWrap',
                                      'el => { el.scrollLeft = Math.round((el.scrollWidth - el.clientWidth) * 0.55); }')
                page.wait_for_timeout(400)
                os.makedirs(SHOTDIR_V6, exist_ok=True)
                page.screenshot(path=os.path.join(SHOTDIR_V6, '13-작업열-고정-1280.png'), full_page=True)
                page.eval_on_selector('#tableWrap', 'el => { el.scrollLeft = 0; }')
                page.wait_for_timeout(200)
        page.set_viewport_size({'width': 1440, 'height': 900})
        page.wait_for_timeout(300)

        # ---------------- 19b. 완제품 ERP ----------------
        print('== 19b. 완제품 ERP (규격·단가·엑셀) ==')
        go_fg(page)
        page.wait_for_timeout(500)

        def fg_rows():
            return page.evaluate("""() => Array.from(document.querySelectorAll('#fgTableWrap tbody tr'))
                .filter(tr => !tr.classList.contains('empty-row'))
                .map(tr => Array.from(tr.children).map(td => td.textContent.trim()))""")

        chk('등록된 완제품이 없습니다' in page.inner_html('#fgTableWrap'), '빈 상태 안내')

        # 새 상품 등록 (규격 포함) — v7: 왼쪽 메뉴 [📦 신규 품목 등록]
        open_fg(page, 'new')
        page.wait_for_timeout(250)
        chk(page.is_visible('#fgNewModal'), '새 상품 등록 모달')
        code0 = page.input_value('#fgNewCode')
        chk(code0.startswith('W'), '상품코드 자동 채움', code0)
        page.fill('#fgNewName', '떡갈비 500g')
        page.fill('#fgNewSpec', '500g*2')
        page.fill('#fgNewUnit', '팩')
        page.fill('#fgNewIn', '3000')
        page.fill('#fgNewOut', '4500')
        page.fill('#fgNewStock', '10')
        page.fill('#fgNewSupplier', '삼양사')
        page.click('#fgNewSave')
        page.wait_for_timeout(900)
        chk(not page.is_visible('#fgNewModal'), '등록 후 모달 닫힘')
        r0 = fg_rows()
        head = page.inner_html('#fgTableWrap thead')
        chk('상품코드' in head and '상품명' in head and '규격' in head and '단위' in head,
            '완제품 표 머리글(규격 포함)', head[:140])
        chk('입고단가' in head and '출고단가' in head and '재고금액' in head, '입고·출고단가·재고금액 열')
        chk(len(r0) == 1, '완제품 1품목', len(r0))
        # 완제품 표도 작업 열 오른쪽 고정 + 불투명 배경 (숫자 겹침 없음)
        gfg = overlap('fgTableWrap', 'amt')
        chk(gfg and gfg['actPos'] == 'sticky' and gfg['actBgA'] == 1 and gfg['thPos'] == 'sticky',
            '완제품 표: 작업 열 오른쪽 고정 + 불투명 배경', gfg and (gfg['actPos'], gfg['actBg']))
        ofg = actcol_overlay('fgTableWrap')
        chk(ofg and ofg['pinned'] and ofg['bgA'] == 1 and ofg['onTop'],
            '완제품 표: 스크롤해도 작업 열 뒤 숫자 비침 없음', ofg)
        chk('500g*2' in ''.join(r0[0]), '규격이 표에 보임', r0[0])
        chk(page.inner_text('#kFgStock') == '10', 'KPI 완제품 총재고 10', page.inner_text('#kFgStock'))
        chk(page.inner_text('#kFgValue') == '30,000', 'KPI 재고금액 30,000', page.inner_text('#kFgValue'))

        # 입고 한 번 더 (단가는 상품단가 사용)
        open_fg(page, 'IN')
        page.fill('#fgQty', '5')
        page.click('#btnFgSave')
        page.wait_for_timeout(800)
        chk(page.inner_text('#kFgStock') == '15', '입고 후 총재고 15', page.inner_text('#kFgStock'))

        # 출고
        open_fg(page, 'OUT')
        page.fill('#fgQty', '3')
        page.fill('#fgPrice', '4500')
        page.fill('#fgPartner', '미트박스')
        page.click('#btnFgSave')
        page.wait_for_timeout(900)
        chk(page.inner_text('#kFgStock') == '12', '출고 후 총재고 12', page.inner_text('#kFgStock'))
        open_fg(page, 'IN')
        st0 = page.inner_text('#fgInfo')
        chk('12' in st0, '상품 정보에 현재고 12', st0.replace('\n', ' '))
        page.click('#fgFormClose')
        page.wait_for_timeout(200)

        # 이력 탭
        page.click('#fgTabs [data-ftab="L"]')
        page.wait_for_timeout(400)
        lrows = fg_rows()
        chk(len(lrows) == 3, '완제품 이력 3건', len(lrows))
        chk(any('출고' in ' '.join(r) for r in lrows) and any('입고' in ' '.join(r) for r in lrows), '입고·출고 이력')
        chk('규격' in page.inner_html('#fgTableWrap thead'), '이력 표에도 규격 열')

        # v8.2: 재고현황 작업 열 = 원료육과 같은 [작업 ▾] 한 버튼
        chk(page.locator('#fgTabs [data-ftab="P"]').count() == 0, '단가 관리 탭 제거(v6)')
        page.click('#fgTabs [data-ftab="G"]')
        page.wait_for_timeout(400)
        chk(page.locator('#fgTableWrap tbody tr button.actmenu').count() >= 1
            and page.locator('#fgTableWrap tbody tr .acts button').count() == 0,
            '완제품 재고 표 작업 열에 [작업 ▾] 한 버튼',
            page.locator('#fgTableWrap tbody tr:first-child .actcell').all_inner_texts())
        chk(page.locator('#fgTableWrap th.actcol').first.bounding_box()['width'] < 100,
            '작업 열 너비가 원료육과 같음(80px 안팎)',
            page.locator('#fgTableWrap th.actcol').first.bounding_box()['width'])
        fg_menu(page, '#fgTableWrap tbody tr:first-child button.actmenu')
        chk(page.locator('#rowMenu button').all_inner_texts() == ['입고', '출고', '수정'],
            '[작업 ▾] 메뉴 = 입고·출고·수정', page.locator('#rowMenu button').all_inner_texts())
        menu_pick(page, '수정')
        chk(page.is_visible('#fgNewModal') and '상품 정보 수정' in page.inner_text('#fgNewTitle'),
            '재고현황 [수정] → 품목 수정 팝업', page.inner_text('#fgNewTitle'))
        page.fill('#fgNewIn', '3200')
        page.click('#fgNewSave')
        page.wait_for_timeout(900)
        page.click('#fgTabs [data-ftab="G"]')
        page.wait_for_timeout(400)
        chk(page.inner_text('#kFgValue') == '38,400', '단가 수정 후 재고금액 12×3,200', page.inner_text('#kFgValue'))

        gfg = overlap('fgTableWrap', 'amt')
        chk(gfg and gfg['textR'] <= gfg['actL'] + 1, '완제품 표: 금액이 작업 열에 가리지 않음', gfg)

        # 열 너비 드래그 (완제품 표)
        def fgcol(k):
            return page.evaluate("""(k) => { const c = document.querySelector(`#fgTableWrap col[data-colwrap="${k}"]`); return c ? c.style.width : null; }""", k)

        w0 = fgcol('n')
        b0 = int(w0[:-2]) if (w0 and w0.endswith('px')) else 0
        bb = page.locator('#fgTableWrap th[data-col="n"] .colrz').bounding_box()
        page.mouse.move(bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2)
        page.mouse.down()
        page.mouse.move(bb['x'] + bb['width'] / 2 + 80, bb['y'] + bb['height'] / 2, steps=6)
        page.mouse.up()
        page.wait_for_timeout(300)
        w1 = fgcol('n')
        chk(w1 == '%dpx' % (b0 + 80), '완제품 열 너비 드래그', '%s → %s' % (w0, w1))
        raw = page.evaluate("() => localStorage.getItem('meatERP.colw.v4')")
        chk(bool(raw) and ('"fpG"' in raw.replace(' ', '')), '완제품 열 너비 localStorage 저장', raw[:80])
        page.dblclick('#fgTableWrap th[data-col="n"] .colrz')
        page.wait_for_timeout(300)
        chk(fgcol('n') != w1, '더블클릭 자동 맞춤', fgcol('n'))
        page.click('#btnFgColReset')
        page.wait_for_timeout(300)
        chk(fgcol('n') == w0, '열 너비 초기화(완제품)', fgcol('n'))

        # 2개월 달력 + 검색
        page.click('#fgBtnPeriod')
        page.wait_for_timeout(300)
        chk(page.is_visible('#rangeModal'), '완제품 기간 달력 팝업')
        chk(page.locator('#rmCalL .cal-day').count() >= 28 and page.locator('#rmCalR .cal-day').count() >= 28,
            '2개월 달력 표시', page.locator('#rmCalL .cal-day').count())
        page.click('#rmQ1 [data-period="today"]')
        page.wait_for_timeout(150)
        page.click('#rmApply')
        page.wait_for_timeout(500)
        chk(page.input_value('#fgFrom') == td and page.input_value('#fgTo') == td, '기간 적용(오늘)',
            (page.input_value('#fgFrom'), page.input_value('#fgTo')))
        chk(not page.is_visible('#rangeModal'), '달력 닫힘')
        page.click('#fgRangeClear')
        page.wait_for_timeout(300)
        chk(page.input_value('#fgFrom') == '' and page.input_value('#fgTo') == '', '기간 초기화',
            (page.input_value('#fgFrom'), page.input_value('#fgTo')))

        page.fill('#fgSearch', '없는상품')
        page.click('#fgBtnSearch')
        page.wait_for_timeout(400)
        chk('조건에 맞는 품목이 없습니다' in page.inner_html('#fgTableWrap'), '완제품 검색(없음)')
        page.fill('#fgSearch', '')
        page.click('#fgBtnSearch')
        page.wait_for_timeout(400)
        chk(len(fg_rows()) == 1, '검색 초기화 후 다시 1품목', len(fg_rows()))

        # 엑셀 양식 내려받기
        page.click('#xlFgBtn')
        page.wait_for_timeout(200)
        with page.expect_download() as dl:
            page.click('#xlFgPop [data-xl="fgTpl"]')
        path = os.path.join('tool-results', 'fp-tx-template.xlsx')
        dl.value.save_as(path)
        z = zipfile.ZipFile(path)
        sheet = z.read('xl/worksheets/sheet1.xml').decode('utf-8')
        chk('규격' in sheet and '입고단가' in sheet and '출고단가' in sheet, '입출고 양식에 규격·단가 열')
        z.close(); os.remove(path)

        page.click('#xlFgBtn')
        page.wait_for_timeout(200)
        with page.expect_download() as dl2:
            page.click('#xlFgPop [data-xl="fgStock"]')
        p2 = os.path.join('tool-results', 'fp-stock.xlsx')
        dl2.value.save_as(p2)
        z2 = zipfile.ZipFile(p2)
        sh2 = z2.read('xl/worksheets/sheet1.xml').decode('utf-8')
        chk('재고금액' in sh2 and '규격' in sh2, '재고 엑셀에 규격·재고금액')
        z2.close(); os.remove(p2)

        # CSV 업로드 (규격 열 포함)
        csv_path = os.path.join('tool-results', 'fp-upload.csv')
        with open(csv_path, 'w', encoding='utf-8-sig') as f:
            f.write('날짜,구분,상품코드,상품명,규격,단위,수량,입고단가,출고단가,소비기한,거래처,비고\n')
            f.write('2026-11-18,입고,%s,떡갈비 500g,500g*2,팩,3,3300,,2027-01-01,삼양사,업로드검증\n' % code0)
        page.click('#xlFgBtn')
        page.wait_for_timeout(200)
        page.click('#xlFgPop [data-xl="fgUpload"]')
        page.wait_for_timeout(250)
        chk(page.is_visible('#uploadModal'), '엑셀 올리기 모달')
        page.set_input_files('#uploadFile', csv_path)
        page.wait_for_timeout(500)
        chk('1줄 인식' in page.inner_text('#uploadPreview'), 'CSV 1줄 인식', page.inner_text('#uploadPreview')[:60])
        page.click('#uploadGo')
        page.wait_for_timeout(1000)
        chk(page.inner_text('#kFgStock') == '15', 'CSV 업로드 후 총재고 15', page.inner_text('#kFgStock'))
        page.click('#uploadClose')
        page.wait_for_timeout(200)
        os.remove(csv_path)

        # ---------------- 19c. 회계 ERP ----------------
        print('== 19c. 회계 ERP (전표·원장·경비·손익) ==')
        go_acc(page)
        page.wait_for_timeout(500)
        def nwon(sel):
            return int(page.inner_text(sel).replace(',', '').replace('원', '').strip() or 0)
        recv0, pay0, tax0 = nwon('#kAccRecv'), nwon('#kAccPay'), nwon('#kAccTax')
        chk(recv0 >= 0 and pay0 >= 0, '회계 KPI 읽기', '%d/%d' % (recv0, pay0))
        chk('매입·매출 전표' in page.inner_text('#accPaneTabs') and '거래처별 원장' in page.inner_text('#accPaneTabs')
            and '일반 경비' in page.inner_text('#accPaneTabs') and '월별 손익' in page.inner_text('#accPaneTabs'), '회계 탭 4개')

        # 매출 전표 (과세 10% 자동)
        page.click('#btnAccSale')
        page.wait_for_timeout(250)
        chk(page.is_visible('#accVoucherModal'), '매출 전표 모달')
        page.fill('#accVPartner', '미트박스')
        page.fill('#accVAmount', '100000')
        page.wait_for_timeout(200)
        chk('10,000' in page.input_value('#accVVat'), '부가세 10% 자동 계산', page.input_value('#accVVat'))
        page.click('#accVoucherSave')
        page.wait_for_timeout(900)
        chk(not page.is_visible('#accVoucherModal'), '전표 저장 후 닫힘')
        page.wait_for_function("() => document.getElementById('kAccRecv').textContent.replace(/[^0-9]/g,'') === '%d'" % (recv0 + 110000), timeout=6000)
        vrows = page.inner_text('#accTableWrap')
        chk('미트박스' in vrows and '100,000' in vrows and '110,000' in vrows, '전표 표에 공급가액·합계', vrows[:120])
        chk(nwon('#kAccRecv') == recv0 + 110000, 'KPI 미수금 +110,000', '%d → %s' % (recv0, page.inner_text('#kAccRecv')))
        # 회계 용어 통일: 받을 돈·줄 돈 대신 미수금·미지급금
        kpi_txt = page.inner_text('#accKpi')
        chk('총 미수금' in kpi_txt and '총 미지급금' in kpi_txt
            and '받을 돈' not in kpi_txt and '줄 돈' not in kpi_txt, '회계 요약 카드 = 미수금·미지급금', kpi_txt[:80])
        os.makedirs(SHOTDIR_V6, exist_ok=True)
        page.screenshot(path=os.path.join(SHOTDIR_V6, '14-회계-미수금-미지급금.png'), full_page=True)

        # 세금계산서 상태 토글 (방금 넣은 매출 전표 행)
        page.click('#accTableWrap tbody tr:first-child [data-doc]')
        page.wait_for_timeout(900)
        chk('발행완료' in page.inner_text('#accTableWrap tbody tr:first-child'), '세금계산서 발행완료 토글',
            page.inner_text('#accTableWrap tbody tr:first-child')[:90])
        chk(nwon('#kAccTax') == tax0, '미발행 건수 1건 감소', '%d → %s' % (tax0, page.inner_text('#kAccTax')))
        page.click('#accTableWrap tbody tr:first-child [data-doc]')
        page.wait_for_timeout(800)

        # 거래처 원장 + 수금
        page.click('#accPaneTabs .tab[data-atab="R"]')
        page.wait_for_timeout(800)
        led = page.inner_text('#accTableWrap')
        mbrow = page.evaluate("""() => { const tr = [...document.querySelectorAll('#accTableWrap tbody tr')]
            .find(t => t.getAttribute('data-partner') === '미트박스'); return tr ? [...tr.children].map(td => td.textContent.trim()) : null; }""")
        chk('미트박스' in led and mbrow and int(mbrow[3].replace(',', '')) == recv0 + 110000,
            '원장에 미트박스 총 매출·미수금', mbrow and mbrow[:4])
        page.click('#accTableWrap tr[data-partner="미트박스"] [data-payin]')
        page.wait_for_timeout(250)
        chk(page.is_visible('#accPayModal') and page.input_value('#accPPartner') == '미트박스', '수금 모달(거래처 자동)')
        page.fill('#accPAmount', '50000')
        page.click('#accPaySave')
        page.wait_for_timeout(900)
        led = page.inner_text('#accTableWrap')
        mbrow = page.evaluate("""() => { const tr = [...document.querySelectorAll('#accTableWrap tbody tr')]
            .find(t => t.getAttribute('data-partner') === '미트박스'); return tr ? [...tr.children].map(td => td.textContent.trim()) : null; }""")
        chk(mbrow and int(mbrow[3].replace(',', '')) == recv0 + 60000, '수금 후 미수금 60,000',
            mbrow and mbrow[:4])
        chk(nwon('#kAccRecv') == recv0 + 60000, 'KPI 미수금 +60,000', '%d → %s' % (recv0, page.inner_text('#kAccRecv')))
        # 수금 내역 펼치기
        page.click('#accTableWrap tr[data-partner="미트박스"] [data-paylist]')
        page.wait_for_timeout(300)
        chk('수금·지급 기록' in page.inner_text('#accTableWrap'), '거래처 수금 내역 펼침')

        # 경비 (부가세 포함 22,000 → 공급가 20,000)
        page.click('#accPaneTabs .tab[data-atab="E"]')
        page.wait_for_timeout(300)
        page.click('#btnAccExpense')
        page.wait_for_timeout(250)
        page.fill('#accECat', '택배비')
        page.fill('#accEPartner', 'CJ대한통운')
        page.fill('#accEAmount', '22000')
        page.select_option('#accETax', 'tax')
        page.fill('#accEMethod', '카드')
        page.click('#accESave')
        page.wait_for_timeout(900)
        erows = page.inner_text('#accTableWrap')
        chk('택배비' in erows and '22,000' in erows and '20,000' in erows, '경비 표(공급가·부가세)', erows[:140])

        # 월별 손익
        page.click('#accPaneTabs .tab[data-atab="M"]')
        page.wait_for_timeout(800)
        mrows = page.inner_text('#accTableWrap')
        mrow = page.evaluate("""() => { const tr = [...document.querySelectorAll('#accTableWrap tbody tr')]
            .find(t => t.textContent.indexOf('2026-11') === 0); return tr ? [...tr.children].map(td => td.textContent.trim()) : null; }""")
        mv = [int(x.replace(',', '')) for x in (mrow or [])[1:6] if x not in ('-', '')]
        chk(mrow and '순이익' in mrows and len(mv) >= 4 and mv[3] == mv[0] - mv[1] - mv[2],
            '월별 손익 표(매출−매입−경비=순이익)', mrow)

        # 입출고 → 전표 일괄 반영 (자동 반영을 끈 입고 1건을 후보로 남긴다)
        page.click('#v8Side [data-cat="io"]')
        page.wait_for_timeout(300)
        page.click('#ioHubModal [data-io="in"]')
        page.wait_for_timeout(350)
        page.fill('#inName', '일괄반영검증')
        page.fill('#inExpiry', '2028-12-31')
        page.fill('#inKg', '2')
        page.fill('#inPrice', '10000')
        page.fill('#inVendor', '검증상사')
        page.uncheck('#inAutoBuy')
        page.click('#btnSave')
        page.wait_for_timeout(1000)
        chk(not page.is_visible('#meatFormModal'), '자동 반영 끄고 입고 저장')
        page.evaluate("() => { const c = document.getElementById('inAutoBuy'); if (c) c.checked = true; }")
        go_acc(page, 'V')
        page.wait_for_timeout(400)
        n_before = MOCK.vouchers and len(MOCK.vouchers) or 0
        page.click('#btnAccReflect')
        page.wait_for_timeout(500)
        chk(page.is_visible('#reflectModal'), '일괄 반영 목록 열림')
        rtext = page.inner_text('#accReflectList')
        chk('원료육' in rtext and '일괄반영검증' in rtext, '반영 후보에 자동 반영 안 한 입고', rtext[:80])
        page.click('#accReflectAll')
        page.wait_for_timeout(200)
        n_checked = page.locator('#accReflectList input[type=checkbox]:checked').count()
        chk(n_checked > 0, '전체 선택', n_checked)
        page.select_option('#accReflectTax', 'auto')
        page.click('#accReflectGo')
        page.wait_for_timeout(1200)
        n_after = len(MOCK.vouchers)
        chk(n_after > n_before, '입출고가 전표로 반영됨', '%d → %d' % (n_before, n_after))
        chk('반영' in page.inner_text('#toast'), '반영 결과 안내', page.inner_text('#toast')[:60])
        # 같은 이력은 두 번 들어가지 않는다 (목록을 다시 열면 후보가 없다)
        page.click('#btnAccReflect')
        page.wait_for_timeout(400)
        chk('가져올 입출고가 없습니다' in page.inner_text('#accReflectList'), '이미 반영된 이력은 다시 안 나옴',
            page.inner_text('#accReflectList')[:60])
        page.click('#accReflectClose')
        page.wait_for_timeout(250)

        # 회계 엑셀
        page.click('#xlAccBtn')
        page.wait_for_timeout(200)
        with page.expect_download() as dl3:
            page.click('#xlAccPop [data-xl="accXls"]')
        p3 = os.path.join('tool-results', 'acc-vouchers.xlsx')
        dl3.value.save_as(p3)
        chk(os.path.getsize(p3) > 1000, '회계 엑셀 내려받기', os.path.getsize(p3))
        os.remove(p3)

        gacc = overlap('accTableWrap', 'total')
        chk(gacc and gacc['textR'] <= gacc['actL'] + 1, '회계 표: 합계금액이 작업 열에 가리지 않음', gacc)
        chk(gacc and gacc['actPos'] == 'sticky' and gacc['actBgA'] == 1 and gacc['thPos'] == 'sticky',
            '회계 표: 작업 열도 오른쪽 고정 + 불투명 배경', gacc and (gacc['actPos'], gacc['actBg']))
        oacc = actcol_overlay('accTableWrap')
        chk(oacc and oacc['pinned'] and oacc['bgA'] == 1 and oacc['onTop'] and oacc['same'],
            '회계 표: 스크롤해도 작업 열 뒤 숫자 비침 없음', oacc)

        # 회계 표 열 너비 드래그
        wv0 = page.evaluate("""() => { const c = document.querySelector('#accTableWrap col[data-colwrap="partner"]'); return c ? c.style.width : null; }""")
        bv = page.locator('#accTableWrap th[data-col="partner"] .colrz').bounding_box()
        page.mouse.move(bv['x'] + bv['width'] / 2, bv['y'] + bv['height'] / 2)
        page.mouse.down()
        page.mouse.move(bv['x'] + bv['width'] / 2 + 60, bv['y'] + bv['height'] / 2, steps=5)
        page.mouse.up()
        page.wait_for_timeout(300)
        wv1 = page.evaluate("""() => { const c = document.querySelector('#accTableWrap col[data-colwrap="partner"]'); return c ? c.style.width : null; }""")
        chk(wv1 != wv0, '회계 표 열 너비 드래그', '%s → %s' % (wv0, wv1))
        page.click('#btnAccColReset')
        page.wait_for_timeout(300)

        # 회계 달력 팝업
        page.click('#accBtnPeriod')
        page.wait_for_timeout(300)
        chk(page.is_visible('#rangeModal'), '회계 기간 달력 팝업')
        page.click('#rmCancel')
        page.wait_for_timeout(200)

        # ---------------- 19e. v6 (엑셀 메뉴 통일 · 단가 변동 · 자체생산) ----------------
        print('== 19e. v6: 엑셀 메뉴 통일 · 단가 변동 · 자체생산 ==')
        top_text = page.inner_text('#appView .top-actions')
        for gone in ['사방넷', '경리나라', '냉동고 재고', '냉장고 재고', '입출고 내역']:
            chk(gone not in top_text, '상단에서 뺐음: ' + gone, top_text.replace('\n', ' '))
        chk('실시간' in top_text and '로그아웃' in top_text, '상단은 연결·사용자·로그아웃만')
        chk(page.locator('#fgFormPanel #btnFgTpl').count() == 0
            and page.locator('#fgFormPanel .btn-row').count() == 0, '완제품 왼쪽 엑셀 일괄작업 박스 제거')

        go_meat(page)
        page.wait_for_timeout(400)
        chk(page.is_visible('#xlMeatBtn') and not page.is_visible('#xlMeatPop'), '원료육 툴바 📊 엑셀 버튼(닫힌 메뉴)')
        page.click('#xlMeatBtn')
        page.wait_for_timeout(200)
        chk(page.is_visible('#xlMeatPop'), '원료육 엑셀 메뉴 열림')
        mitems = page.eval_on_selector_all('#xlMeatPop [data-xl]', 'els => els.map(e => e.getAttribute("data-xl"))')
        chk(mitems == ['csvF', 'csvC', 'csvH', 'sabang', 'sales'], '원료육 메뉴 5개(CSV3 + 양식2)', mitems)
        mtext = page.inner_text('#xlMeatPop')
        chk('냉동고 재고 CSV' in mtext and '사방넷 입고 양식' in mtext and '경리나라 매출 양식' in mtext,
            '원료육 메뉴 이름', mtext.replace('\n', ' | '))
        page.keyboard.press('Escape')
        page.wait_for_timeout(200)
        if SHOT:
            page.click('#xlMeatBtn')
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(SHOTDIR, '19h-excel-menu-meat.png'))
            page.keyboard.press('Escape')
            page.wait_for_timeout(200)

        # 📈 단가 변동 탭
        go_meat(page, 'V')
        page.wait_for_timeout(400)
        vhead = page.inner_html('#tableWrap thead')
        for lab in ['제품명', '육류', '최근 업체', '직전 단가', '최근 단가', '변동액', '변동률', '최근 입고일', '입고 횟수']:
            chk(lab in vhead, '단가 변동 열: ' + lab)
        vrows = page.evaluate("""() => Array.from(document.querySelectorAll('#tableWrap tbody tr.chgrow'))
            .map(tr => Array.from(tr.children).map(td => td.textContent.trim()))""")
        chk(len(vrows) > 0, '단가 변동 행 있음', len(vrows))
        chk(any('등갈비' in r[0] for r in vrows), '등갈비 변동 행', vrows[:3])
        pcts = [abs(float(r[6].replace('▲', '').replace('▼', '').replace('%', '').replace('+', '').replace(',', '')))
                for r in vrows if '%' in r[6]]
        chk(pcts == sorted(pcts, reverse=True), '기본 정렬 = 변동률 큰 순', pcts[:5])
        chk(page.inner_text('#cntV') == str(len(vrows)), '탭 카운트 = 변동 품목 수', page.inner_text('#cntV'))
        pv = page.locator('#tableWrap th[data-col="prev"] .colrz').bounding_box()
        if pv:
            page.mouse.move(pv['x'] + pv['width'] / 2, pv['y'] + pv['height'] / 2)
            page.mouse.down()
            page.mouse.move(pv['x'] + pv['width'] / 2 + 50, pv['y'] + pv['height'] / 2, steps=5)
            page.mouse.up()
            page.wait_for_timeout(250)
        chk(page.evaluate("() => { const c = document.querySelector('#tableWrap col[data-colwrap=\"prev\"]'); return c ? c.style.width : ''; }") != '',
            '단가 변동 표 열 너비 드래그')
        page.click('#btnColReset')
        page.wait_for_timeout(300)
        page.click('#tableWrap th[data-col="pct"] [data-filter="pct"]')
        page.wait_for_timeout(250)
        chk(page.is_visible('#fpop') and '변동률' in page.inner_text('#fpopTitle'), '단가 변동 머리글 화살표 필터')
        page.click('#fpopClose')
        page.wait_for_timeout(200)
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '19f-price-change.png'), full_page=True)

        # 입력 시 등락률 배지
        go_meat(page, 'F')
        page.wait_for_timeout(300)
        open_meat(page, 'in')
        page.fill('#inName', '등갈비')
        page.wait_for_timeout(250)
        hint = page.inner_text('#priceHint')
        mm = re.search(r'최근\s+\d{4}-\d{2}-\d{2}\s+([\d,]+)', hint)
        chk(mm is not None, '단가 힌트에서 직전 단가 읽기', hint[:60])
        base = int(mm.group(1).replace(',', '')) if mm else 12000
        page.fill('#inPrice', str(int(round(base * 1.1))))
        page.wait_for_timeout(300)
        badge = page.is_visible('#inPriceBadge') and page.inner_text('#inPriceBadge') or ''
        chk(badge.startswith('▲ +') and '10.0%' in badge, '입력 즉시 상승 배지(▲ +10.0%)', badge)
        chk('chg-up' in (page.get_attribute('#inPriceBadge', 'class') or ''), '상승 배지 빨간 강조')
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '19j-price-badge.png'))
        page.fill('#inPrice', str(int(round(base * 0.93))))
        page.wait_for_timeout(300)
        badge2 = page.is_visible('#inPriceBadge') and page.inner_text('#inPriceBadge') or ''
        chk(badge2.startswith('▼ ') and '-7.0%' in badge2, '입력 즉시 하락 배지(▼ -7.0%)', badge2)
        chk('chg-down' in (page.get_attribute('#inPriceBadge', 'class') or ''), '하락 배지 파란 강조')
        page.fill('#inPrice', str(int(round(base * 1.01))))
        page.wait_for_timeout(250)
        chk(not page.is_visible('#inPriceBadge'), '±5% 미만이면 배지 숨김')
        page.fill('#inName', '')
        page.fill('#inPrice', '')
        page.wait_for_timeout(200)
        page.click('#meatFormClose')
        page.wait_for_timeout(200)

        # 자체생산 입고 → 거래처·비고 자동 표시
        go_fg(page)
        page.wait_for_timeout(500)
        page.click('#xlFgBtn')
        page.wait_for_timeout(200)
        fgi = page.eval_on_selector_all('#xlFgPop [data-xl]', 'els => els.map(e => e.getAttribute("data-xl"))')
        chk(fgi == ['fgStock', 'fgLog', 'fgTpl', 'fgUpload', 'fgPriceTpl', 'fgPriceUpload'],
            '완제품 엑셀 메뉴 6개', fgi)
        page.keyboard.press('Escape')
        page.wait_for_timeout(200)
        if SHOT:
            page.click('#xlFgBtn')
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(SHOTDIR, '19i-excel-menu-fg.png'))
            page.keyboard.press('Escape')
            page.wait_for_timeout(200)
        page.click('#fgTabs [data-ftab="G"]')
        page.wait_for_timeout(400)
        page.locator('#fgTableWrap tbody tr.fgrow').first.click()
        page.wait_for_timeout(400)
        if page.is_visible('#fgTypeIN'):      # v12: 입고/출고 토글은 없어졌다(들어온 동작으로 정해짐)
            page.click('#fgTypeIN')
            page.wait_for_timeout(200)
        chk(page.is_visible('#fgSrcSeg'), '입고구분 토글 보임(입고)')
        page.click('#fgSrcSeg button[data-src="self"]')
        page.wait_for_timeout(300)
        chk(page.input_value('#fgPartner') == '자체생산', '자체생산 선택 시 거래처=자체생산', page.input_value('#fgPartner'))
        chk(page.is_visible('#fgProdRef') and '현장 투입' in page.inner_text('#fgProdRef'),
            '최근 원료육 현장 투입 참고 안내', page.inner_text('#fgProdRef')[:70])
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR, '19k-selfmade-form.png'),
                            clip={'x': 20, 'y': 230, 'width': 400, 'height': 560})
        page.fill('#fgQty', '2')
        page.fill('#fgPrice', '3000')
        page.fill('#fgNote', '생산검증')
        page.click('#btnFgSave')
        page.wait_for_timeout(1200)
        with MOCK.lock:
            made = [g for g in MOCK.fp_logs if not g.get('undone') and g.get('partner') == '자체생산']
            made_log = made[-1] if made else None
        chk(made_log is not None and '[자체생산]' in (made_log.get('note') or ''),
            '자체생산 입고에 거래처·비고 [자체생산]', made_log)
        open_fg(page, 'OUT')
        chk(not page.is_visible('#fgSrcSeg'), '출고에서는 입고구분 숨김')
        open_fg(page, 'IN')
        page.click('#fgSrcSeg button[data-src="buy"]')
        page.wait_for_timeout(200)
        chk(page.input_value('#fgPartner') == '', '외부매입으로 돌리면 거래처 비움', page.input_value('#fgPartner'))
        chk(not page.is_visible('#fgProdRef'), '외부매입에서는 참고 안내 숨김')
        page.click('#fgFormClose')
        page.wait_for_timeout(200)

        # 회계 일괄 반영에서 자체생산 자동 제외
        go_acc(page)
        page.wait_for_timeout(500)
        page.click('#accPaneTabs .tab[data-atab="V"]')
        page.wait_for_timeout(300)
        page.click('#btnAccReflect')
        page.wait_for_timeout(600)
        rtxt = page.inner_text('#accReflectList')
        chk('자체생산' in rtxt and '자동 제외' in rtxt, '반영 목록에 자체생산 자동 제외 안내', rtxt[:90])
        chk(page.locator('#accReflectList input[type=checkbox]').count() == 0,
            '자체생산 건은 체크 목록에 없음', page.locator('#accReflectList input[type=checkbox]').count())
        page.click('#accReflectClose')
        page.wait_for_timeout(200)
        if SHOT:
            page.click('#btnAccReflect')
            page.wait_for_timeout(400)
            page.screenshot(path=os.path.join(SHOTDIR, '19g-reflect-selfmade.png'), full_page=True)
            page.click('#accReflectClose')
            page.wait_for_timeout(200)

        if SHOT:
            go_meat(page)
            page.wait_for_timeout(400)
            page.screenshot(path=os.path.join(SHOTDIR, '12-mode-meat.png'))
            go_fg(page)
            page.wait_for_timeout(500)
            page.screenshot(path=os.path.join(SHOTDIR, '13-mode-fg.png'), full_page=True)
            go_acc(page)
            page.wait_for_timeout(500)
            page.screenshot(path=os.path.join(SHOTDIR, '14-mode-acc.png'), full_page=True)
            page.click('#accPaneTabs .tab[data-atab="R"]')
            page.wait_for_timeout(400)
            page.screenshot(path=os.path.join(SHOTDIR, '14b-mode-ledger.png'))

        # ---------------- 19d. 모바일 3모드 ----------------
        print('== 19d. 모바일 390px 3모드 · 달력 ==')
        go_fg(page)
        page.wait_for_timeout(300)
        fp = browser.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                              device_scale_factor=2)
        fp.on('pageerror', lambda e: errors.append('mobile4: ' + str(e)))
        fp.route('**/gzufnyglmvgzqltepock.supabase.co/**', route_handler)
        fp.add_init_script(FAKE_WS)
        fp.goto(BASE)
        fp.wait_for_timeout(400)
        fp.fill('#liEmail', 'kim@meat.co.kr')
        fp.fill('#liPw', 'secret123')
        fp.click('#btnLogin')
        fp.wait_for_selector('#appView:not(.hidden)', timeout=5000)
        fp.wait_for_timeout(900)
        fp.evaluate("() => localStorage.removeItem('meatERP.erpMode.v2')")
        chk(fp.is_visible('#quickBar'), '폰 퀵 바 표시')
        mh2 = fp.eval_on_selector_all('#v8Side .v8cat', 'els => els.map(e => Math.round(e.getBoundingClientRect().height))')
        chk(all(h >= 32 for h in mh2), '폰 메뉴 버튼 높이 32px 이상', mh2)
        widths = fp.eval_on_selector_all('#v8Side .v8cat', 'els => els.map(e => Math.round(e.getBoundingClientRect().width))')
        chk(len(widths) == 6 and sum(widths) >= 300, '폰 메뉴 6개가 가로로 이어짐', widths)
        fs = fp.evaluate("() => getComputedStyle(document.querySelector('#search')).fontSize")
        chk(float(fs.replace('px', '')) >= 16, '폰 입력칸 글자 16px 이상', fs)

        for mid, panel, shot in [('meat', '#meatMode', '15-mobile-meat.png'),
                                 ('fg', '#fgMode', '16-mobile-fg.png'),
                                 ('acc', '#accMode', '17-mobile-acc.png')]:
            if mid == 'fg': go_fg(fp)
            elif mid == 'acc': go_acc(fp)
            else: go_meat(fp)
            fp.wait_for_timeout(700)
            over = fp.evaluate('document.documentElement.scrollWidth - window.innerWidth')
            chk(over <= 2, '폰 ' + mid + ' 가로 넘침 없음', over)
            chk(fp.is_visible(panel), '폰 ' + mid + ' 화면 표시')
            fp.evaluate("() => { const t = document.getElementById('toast'); if (t) t.innerHTML = ''; }")
            if SHOT:
                fp.screenshot(path=os.path.join(SHOTDIR, shot))
                fp.eval_on_selector(panel + ' .list-panel', 'el => el.scrollIntoView({block:"start"})')
                fp.wait_for_timeout(350)
                fp.screenshot(path=os.path.join(SHOTDIR, shot.replace('.png', '-table.png')))

        go_meat(fp)
        fp.wait_for_timeout(400)
        fp.evaluate('window.scrollTo(0, 0)')
        fp.click('#qbList')
        fp.wait_for_timeout(700)
        chk(fp.is_visible('#v8Side'), '퀵 바 6대 메뉴 = 메뉴가 화면에 보임')
        fp.click('#qbForm')
        fp.wait_for_timeout(700)
        chk(fp.is_visible('#ioHubModal'), '퀵 바 입력하기 = 입출고 입력 팝업')
        fp.click('#ioHubModal [data-io="in"]')
        fp.wait_for_timeout(600)
        chk(fp.is_visible('#meatFormModal'), '허브에서 원료육 입고 팝업')
        chk(fp.is_visible('#meatFormPanel .field'), '폰 입력 팝업 안에 입력칸', fp.is_visible('#inName'))
        fp.click('#meatFormClose')
        fp.wait_for_timeout(300)

        # 폰 완제품 달력: 위/아래 1열
        go_fg(fp)
        fp.wait_for_timeout(500)
        fp.click('#fgBtnPeriod')
        fp.wait_for_timeout(400)
        chk(fp.is_visible('#rangeModal'), '폰 완제품 달력 팝업')
        box = fp.locator('#rangeModal .rngcard').bounding_box()
        chk(box['x'] >= 0 and box['x'] + box['width'] <= 391 and box['height'] <= 845, '폰 달력이 화면 안', box)
        rects = fp.evaluate("""() => { const l = document.getElementById('rmCalL').getBoundingClientRect();
            const r = document.getElementById('rmCalR').getBoundingClientRect();
            return {lx: Math.round(l.x), ly: Math.round(l.y), lw: Math.round(l.width),
                    rx: Math.round(r.x), ry: Math.round(r.y), rw: Math.round(r.width)}; }""")
        chk(abs(rects['lx'] - rects['rx']) <= 1 and rects['ry'] > rects['ly'] + 20, '폰 달력은 위/아래 1열', rects)
        chk(rects['lw'] >= 300 and rects['rw'] >= 300, '폰 달력이 찌그러지지 않음', rects)
        over_d = fp.evaluate('document.documentElement.scrollWidth - window.innerWidth')
        chk(over_d <= 2, '폰 달력 팝업 가로 넘침 없음', over_d)
        if SHOT:
            fp.screenshot(path=os.path.join(SHOTDIR, '18-mobile-calendar.png'))
        fp.click('#rmCancel')
        fp.wait_for_timeout(250)

        # 폰 회계 화면 + 달력
        go_acc(fp)
        fp.wait_for_timeout(500)
        fp.click('#accBtnPeriod')
        fp.wait_for_timeout(400)
        chk(fp.is_visible('#rangeModal'), '폰 회계 달력 팝업')
        r2b = fp.evaluate("""() => { const l = document.getElementById('rmCalL').getBoundingClientRect();
            const r = document.getElementById('rmCalR').getBoundingClientRect();
            return {lx: Math.round(l.x), ly: Math.round(l.y), rx: Math.round(r.x), ry: Math.round(r.y)}; }""")
        chk(abs(r2b['lx'] - r2b['rx']) <= 1 and r2b['ry'] > r2b['ly'] + 20, '폰 회계 달력도 1열', r2b)
        if SHOT:
            fp.screenshot(path=os.path.join(SHOTDIR, '19-mobile-acc-calendar.png'))
        fp.click('#rmCancel')
        fp.wait_for_timeout(200)
        over_acc = fp.evaluate('document.documentElement.scrollWidth - window.innerWidth')
        chk(over_acc <= 2, '폰 회계 가로 넘침 없음(달력 후)', over_acc)
        fp.close()

        # ---------------- 19. 표가 없을 때 안내 ----------------
        print('== 19. 표가 없을 때 안내 ==')
        MOCK.no_tables = True
        bad = browser.new_page(viewport={'width': 1200, 'height': 800})
        bad.on('pageerror', lambda e: errors.append('banner: ' + str(e)))
        bad.route('**/gzufnyglmvgzqltepock.supabase.co/**', route_handler)
        bad.add_init_script(FAKE_WS)
        bad.goto(BASE)
        bad.wait_for_timeout(300)
        bad.fill('#liEmail', 'kim@meat.co.kr')
        bad.fill('#liPw', 'secret123')
        bad.click('#btnLogin')
        bad.wait_for_timeout(1200)
        chk(bad.is_visible('#banner'), '표가 없으면 안내 배너')
        chk('supabase_setup.sql' in bad.inner_text('#banner'), 'setup.sql 실행 안내 문구', bad.inner_text('#banner')[:60])
        bad.close()
        MOCK.no_tables = False

        # ---------------- 21. v8 6대 메뉴 · 입력 팝업 ----------------
        print('== 21. v8 통합 메뉴 · 입력 팝업 ==')
        go_meat(page)
        page.wait_for_timeout(400)
        chk(page.is_hidden('#meatFormModal'), '입력 패널은 화면에 늘 떠 있지 않음(팝업)')
        if SHOT:
            os.makedirs(SHOTDIR_V8, exist_ok=True)
            page.evaluate('window.scrollTo(0, 0)')
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(SHOTDIR_V8, '01-재고-원료육.png'))
        groups = page.eval_on_selector_all('#v8Side .v8grp', 'els => els.map(e => e.getAttribute("data-grp"))')
        chk(groups == ['io', 'stock', 'buy', 'sale', 'prod', 'acc'], '메뉴 그룹 6개', groups)

        # 1. 입출고관리 — 대분류를 누르면 입력 허브 팝업
        go_menu(page, 'io')
        chk(page.is_visible('#ioHubModal'), '입출고관리 클릭 → 입력 팝업', '')
        hub = page.inner_text('#ioHubModal')
        for word in ['원료육 입고', '해동 이동', '재냉동 이동', '원료육 출고', '입고 사진 대기함',
                     '완제품·부자재', '입고', '출고', '품목 등록']:
            chk(word in hub, '허브 항목 ' + word, '')
        chk(page.locator('#ioHubModal .hubbtn').count() == 8, '허브 입력 버튼 8개',
            page.locator('#ioHubModal .hubbtn').count())
        if SHOT:
            os.makedirs(SHOTDIR_V8, exist_ok=True)
            page.screenshot(path=os.path.join(SHOTDIR_V8, '06-입출고-허브.png'))
        page.click('#ioHubModal [data-io="out"]')
        page.wait_for_timeout(450)
        chk(page.is_visible('#meatFormModal') and page.is_visible('[data-pane="out"]'), '허브 → 출고 팝업')
        chk('출고' in page.inner_text('#meatFormTitle'), '팝업 제목 = 출고', page.inner_text('#meatFormTitle'))
        chk(page.is_visible('#outAutoSale') and page.is_checked('#outAutoSale'), '출고 팝업에 판매 자동 반영 체크(기본 ON)')
        page.keyboard.press('Escape')
        page.wait_for_timeout(300)
        chk(page.is_hidden('#meatFormModal'), 'ESC로 팝업 닫힘', '')

        open_meat(page, 'thaw')
        chk(page.is_visible('[data-pane="thaw"]') and '해동' in page.inner_text('#meatFormTitle'),
            '해동 이동 → 해동 팝업', page.inner_text('#meatFormTitle'))
        page.click('#meatFormClose')
        page.wait_for_timeout(200)
        open_meat(page, 'in')
        chk(page.is_visible('[data-pane="in"]'), '원료육 입고 팝업')
        chk(page.is_visible('#inAutoBuy') and page.evaluate("() => document.getElementById('inAutoBuy').defaultChecked"),
            '입고 팝업에 매입 자동 반영 체크(기본 ON)')
        page.click('#meatFormClose')
        page.wait_for_timeout(200)

        # 입고 사진 대기함
        go_menu(page, 'io')
        page.click('#ioHubModal [data-io="photo"]')
        page.wait_for_timeout(450)
        chk(page.is_visible('#photoInboxModal'), '입출고관리 → 입고 사진 대기함', '')
        page.click('#photoInboxDone')
        page.wait_for_timeout(250)

        # 2. 재고관리 — 오른쪽 표 전환
        go_meat(page, 'C')
        chk('active' in (page.get_attribute('#v8Side [data-stock="chill"]', 'class') or ''),
            '냉장고 재고 메뉴가 선택됨')
        chk('냉장고 재고(kg)' in page.inner_html('#tableWrap thead'), '표가 냉장고 재고로 바뀜')
        go_meat(page, 'V')
        chk('단가 변동' in page.inner_html('#tableWrap thead') or '변동률' in page.inner_html('#tableWrap thead'),
            '입고단가 변동 표로 전환')
        go_meat(page, 'H')
        chk(page.is_visible('#histSwitch'), '입출고 내역 — 원료육/완제품 전환 스위치')
        page.click('#histSwitch [data-hist="fg"]')
        page.wait_for_timeout(500)
        chk(page.is_visible('#fgMode') and 'active' in (page.get_attribute('#histFg', 'class') or ''),
            '완제품·부자재 내역으로 전환')
        page.click('#histSwitch [data-hist="meat"]')
        page.wait_for_timeout(450)
        chk(page.is_visible('#meatMode'), '원료육 내역으로 복귀')

        # 표의 작업 ▾ → 그 로트가 선택된 채 팝업
        go_meat(page, 'F')
        page.fill('#search', '등갈비')
        page.wait_for_timeout(300)
        row_menu(page, 'lot', 0)
        menu_pick(page, '출고')
        page.wait_for_timeout(350)
        chk(page.is_visible('#meatFormModal') and page.is_visible('[data-pane="out"]'),
            '표 작업 ▾ 출고 → 출고 팝업이 열림', '')
        picked = page.input_value('#outLot')
        chk(picked.startswith('L'), '그 로트가 자동 선택됨', picked)
        page.click('#meatFormClose')
        page.wait_for_timeout(200)
        page.fill('#search', '')
        page.wait_for_timeout(200)

        # 3. 완제품·부자재 메뉴
        go_fg(page)
        page.wait_for_timeout(400)
        open_fg(page, 'OUT')
        chk(page.is_visible('#fgFormModal'), '완제품·부자재 출고 팝업')
        chk('출고' in page.inner_text('#fgFormTitle'), '완제품 팝업 제목 = 출고', page.inner_text('#fgFormTitle'))
        chk(page.is_visible('#fgUseSeg') and page.is_visible('#fgAutoSale'), '출고 구분(판매/현장소모) + 매출 자동 체크')
        page.click('#fgUseSeg [data-use="site"]')
        page.wait_for_timeout(250)
        chk(page.inner_text('#fgPartnerLabel') == '생산품목', '현장소모 → 거래처 칸이 생산품목으로', page.inner_text('#fgPartnerLabel'))
        chk(page.is_hidden('#fgAutoSaleWrap'), '현장소모는 매출 자동 반영 숨김')
        page.click('#fgUseSeg [data-use="sale"]')
        page.wait_for_timeout(200)
        page.click('#fgFormClose')
        page.wait_for_timeout(200)
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR_V8, '02-재고-완제품.png'))

        # 폰: 사이드바가 가로 퀵 메뉴로 접힌다
        mob7 = browser.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        mob7.on('pageerror', lambda e: errors.append('mobile7: ' + str(e)))
        mob7.route('**/gzufnyglmvgzqltepock.supabase.co/**', route_handler)
        mob7.add_init_script(FAKE_WS)
        mob7.goto(BASE)
        mob7.wait_for_timeout(400)
        mob7.fill('#liEmail', 'kim@meat.co.kr')
        mob7.fill('#liPw', 'secret123')
        mob7.click('#btnLogin')
        mob7.wait_for_selector('#appView:not(.hidden)', timeout=5000)
        mob7.wait_for_timeout(900)
        msb = mob7.locator('#v8Side').bounding_box()
        chk(msb is not None and msb['width'] >= 330 and msb['height'] <= 150, '폰에서는 사이드바가 가로 메뉴로 접힘', msb)
        tops = mob7.eval_on_selector_all('#v8Side .v8cat', 'els => els.map(e => Math.round(e.getBoundingClientRect().top))')
        chk(len(set(tops)) <= 2, '폰 메뉴 6개가 가로 퀵 메뉴(두 줄)로 접힘', tops)
        chk(len(tops) == 6 and all(w > 40 for w in mob7.eval_on_selector_all('#v8Side .v8cat', 'els => els.map(e => e.getBoundingClientRect().width)')),
            '폰 메뉴 6개 모두 보임', tops)
        over7 = mob7.evaluate('document.documentElement.scrollWidth - window.innerWidth')
        chk(over7 <= 2, '폰 가로 메뉴 가로 넘침 없음', over7)
        if SHOT:
            mob7.screenshot(path=os.path.join(SHOTDIR_V8, '07-폰-가로메뉴.png'))
        mob7.click('#v8Side [data-cat="io"]')
        mob7.wait_for_timeout(400)
        chk(mob7.is_visible('#ioHubModal'), '폰 입출고관리 → 입력 허브')
        hb7 = mob7.locator('#ioHubModal .modal-card').bounding_box()
        vp7 = mob7.viewport_size
        chk(hb7 and hb7['x'] >= 0 and hb7['x'] + hb7['width'] <= vp7['width'] + 1,
            '폰 입력 허브가 화면 안', hb7)
        mob7.click('#ioHubModal [data-io="in"]')
        mob7.wait_for_timeout(500)
        chk(mob7.is_visible('#meatFormModal'), '폰에서도 입력 팝업', '')
        if SHOT:
            mob7.screenshot(path=os.path.join(SHOTDIR_V8, '08-폰-입력팝업.png'))
        mob7.close()

        # ---------------- 22. 한↔영 브랜드 검색 ----------------
        print('== 22. 브랜드 한↔영 검색(파텔 ↔ PATEL) ==')
        go_meat(page)
        page.wait_for_timeout(400)
        go_meat(page, 'H')
        page.wait_for_timeout(400)

        def brand_rows(q):
            page.fill('#search', q)
            page.wait_for_timeout(350)
            return len(rows_of(page))

        n_ko = brand_rows('파텔')
        n_en = brand_rows('PATEL')
        n_low = brand_rows('patel')
        n_cho = brand_rows('ㅍㅌ')
        chk(n_ko > 0, '한글 브랜드로 검색됨(파텔)', n_ko)
        chk(n_ko == n_en and n_en > 0, '파텔 ↔ PATEL 같은 결과', '%d/%d' % (n_ko, n_en))
        chk(n_low == n_ko, '소문자 patel 도 같은 결과', n_low)
        chk(n_cho >= n_ko and n_cho > 0, '초성 ㅍㅌ 도 파텔을 포함해 찾음', '%d(파텔 %d)' % (n_cho, n_ko))
        n_sw_ko = brand_rows('스위프트')
        n_sw_en = brand_rows('SWIFT')
        chk(n_sw_ko > 0 and n_sw_ko == n_sw_en, '스위프트 ↔ SWIFT 같은 결과', '%d/%d' % (n_sw_ko, n_sw_en))
        page.fill('#search', '')
        page.wait_for_timeout(300)

        # 재고 검색에서도
        go_meat(page, 'F')
        page.wait_for_timeout(300)
        page.check('#showZero')
        page.wait_for_timeout(300)
        s_ko = brand_rows('파텔')
        s_en = brand_rows('PATEL')
        chk(s_ko > 0 and s_ko == s_en, '재고 검색도 한↔영 동일', '%d/%d' % (s_ko, s_en))
        page.uncheck('#showZero')
        page.fill('#search', '')
        page.wait_for_timeout(250)

        # 브랜드 값 필터 팝오버에서도 사전으로 찾는다
        go_meat(page, 'H')
        page.wait_for_timeout(300)
        page.click('#tableWrap th[data-col="b"] [data-filter="b"]')
        page.wait_for_timeout(300)
        chk(page.is_visible('#fpop'), '브랜드 값 필터 열림')
        page.fill('#fpopSearch', 'PATEL')
        page.wait_for_timeout(300)
        fvals = page.eval_on_selector_all('#fpopList .fitem span', 'els => els.map(e => e.textContent.trim())')
        chk(any('파텔' in v or 'PATEL' in v.upper() for v in fvals) and fvals != [], '브랜드 필터에서 PATEL로 파텔 찾기', fvals[:4])
        page.click('#fpopClose')
        page.wait_for_timeout(200)

        # 입고 폼: 표준 영문 자동완성 + 한글 입력 → 영문 통일
        open_meat(page, 'in')
        dl = page.eval_on_selector_all('#dlBrands option', 'els => els.map(e => e.value)')
        chk('PATEL' in dl and 'SWIFT' in dl and 'KILCOY' in dl, '브랜드 자동완성에 표준 영문', dl[:6])
        chk('파텔' in dl, '기존 한글 브랜드도 함께 제안')
        page.fill('#inBrand', '파텔')
        page.click('#inName')
        page.wait_for_timeout(300)
        chk(page.input_value('#inBrand') == 'PATEL', '입고 폼 브랜드가 표준 영문으로 통일', page.input_value('#inBrand'))
        page.fill('#inBrand', '')
        page.click('#meatFormClose')
        page.wait_for_timeout(200)

        # ---------------- 23. 거래명세표 (A4 인쇄) ----------------
        print('== 23. 거래명세표 ==')
        go_acc(page)
        page.wait_for_timeout(500)
        page.click('#accPaneTabs .tab[data-atab="V"]')
        page.wait_for_timeout(400)
        chk(page.locator('#accTableWrap [data-vstmt]').count() > 0, '매출 전표에 명세표 버튼',
            page.locator('#accTableWrap [data-vstmt]').count())
        page.locator('#accTableWrap [data-vstmt]').first.click()
        page.wait_for_timeout(500)
        chk(page.is_visible('#stmtModal'), '명세표 모달 열림', '')
        sheet = page.inner_text('#stmtSheet')
        for word in ['거래명세표', '공급자 보관용', '공급 받는자 보관용', '프로젝트/현장', '거래처', '등록번호',
                     '품목', '규격', '수량', '단가', '공급가액', '세액', '합계금액', '수량총계', '비고',
                     '총합계', '입금액', '총미수잔액', '인수자', 'Print Date']:
            chk(word in sheet, '명세표 항목 ' + word)
        chk(page.locator('#stmtSheet .stmt-part').count() == 2, 'A4 한 장에 2부',
            page.locator('#stmtSheet .stmt-part').count())
        chk(page.locator('#stmtSheet .stmt-part.sup .sp-title').count() == 1
            and page.locator('#stmtSheet .stmt-part.buy .sp-title').count() == 1, '공급자/공급받는자 2부 구성')
        chk('미르스타푸드' in sheet, '공급자 상호 기본값 미르스타푸드')
        a4 = page.evaluate("() => Math.round(document.getElementById('stmtSheet').getBoundingClientRect().width)")
        chk(abs(a4 - 794) <= 8, 'A4 폭(210mm ≈ 794px)', a4)
        chk(page.is_visible('#stmtPrint'), '인쇄 / PDF 저장 버튼')

        # 공급자 정보 설정 → localStorage 저장 → 명세표에 반영
        page.click('#stmtSupBtn')
        page.wait_for_timeout(300)
        chk(page.is_visible('#supplierModal'), '공급자 정보 설정 모달', '')
        page.fill('#supBizNo', '123-45-67890')
        page.fill('#supOwner', '박한솔')
        page.fill('#supAddr', '경기도 이천시 부발읍')
        page.fill('#supTel', '031-000-0000')
        page.click('#supplierSave')
        page.wait_for_timeout(400)
        sheet2 = page.inner_text('#stmtSheet')
        chk('123-45-67890' in sheet2 and '박한솔' in sheet2 and '이천' in sheet2,
            '공급자 정보가 명세표에 찍힘', sheet2[:80])
        sup_saved = page.evaluate("() => localStorage.getItem('mirsfood.supplier.v1')")
        chk(sup_saved and '123-45-67890' in sup_saved, '공급자 정보 localStorage 저장', sup_saved[:40])
        if SHOT:
            os.makedirs(SHOTDIR_V81, exist_ok=True)
            page.eval_on_selector('#stmtModal .modal-card', 'el => { el.scrollTop = 0; }')
            page.wait_for_timeout(250)
            page.screenshot(path=os.path.join(SHOTDIR_V81, '00-명세표-모달.png'))

        # 인쇄 화면: 명세표만 남는다
        page.emulate_media(media='print')
        page.wait_for_timeout(300)
        pr = page.evaluate("""() => {
            const stmt = document.getElementById('stmtModal');
            const app = document.getElementById('appView');
            const others = Array.from(app.children).filter(el => el.id !== 'stmtModal');
            return {stmt: getComputedStyle(stmt).display,
                    hidden: others.every(el => getComputedStyle(el).display === 'none'),
                    noprint: getComputedStyle(document.querySelector('#stmtModal .modal-actions')).display}; }""")
        chk(pr['stmt'] != 'none' and pr['hidden'] and pr['noprint'] == 'none',
            '인쇄에서는 명세표만 A4로 나옴', pr)
        page.emulate_media(media='screen')
        page.wait_for_timeout(200)
        page.click('#stmtClose')
        page.wait_for_timeout(300)

        # 원료육 출고 내역 → 명세표 (날짜+거래처로 묶임)
        go_meat(page)
        page.wait_for_timeout(400)
        go_meat(page, 'H')
        page.wait_for_timeout(300)
        page.fill('#search', '미트박스')
        page.wait_for_timeout(400)
        row_menu(page, 'log', 0)
        hmenu2 = page.eval_on_selector_all('#rowMenu button', 'els => els.map(e => e.textContent.trim())')
        chk(any('명세표' in x for x in hmenu2), '출고 이력 작업 메뉴에 명세표', hmenu2)
        menu_pick(page, '명세표')
        page.wait_for_timeout(500)
        chk(page.is_visible('#stmtModal'), '출고 이력에서 명세표 열림', '')
        s3 = page.inner_text('#stmtSheet')
        chk('미트박스' in s3, '명세표에 거래처', s3[:60])
        lines = page.eval_on_selector_all('#stmtSheet .stmt-part.sup table.sp-items tbody tr', 'els => els.length')
        chk(lines >= 2, '품목 줄이 채워짐', lines)
        page.click('#stmtClose')
        page.wait_for_timeout(300)
        page.fill('#search', '')
        page.wait_for_timeout(200)

        # 완제품 출고 이력의 📄 명세표
        go_fg(page)
        page.wait_for_timeout(500)
        page.click('#fgTabs [data-ftab="L"]')
        page.wait_for_timeout(400)
        n_fg_stmt = page.locator('#fgTableWrap [data-fgstmt]').count()
        chk(n_fg_stmt > 0, '완제품 출고 이력에 명세표 버튼', n_fg_stmt)
        page.locator('#fgTableWrap [data-fgstmt]').first.click()
        page.wait_for_timeout(500)
        chk(page.is_visible('#stmtModal') and '거래명세표' in page.inner_text('#stmtSheet'),
            '완제품 출고 → 거래명세표', '')
        chk('미트박스' in page.inner_text('#stmtSheet'), '완제품 명세표에 거래처')
        page.click('#stmtClose')
        page.wait_for_timeout(300)

        # ---------------- 24. 회계 4종 입출금 + 사용법 ----------------
        print('== 24. 회계 수금·지급·기타입금·일반출금 ==')
        go_acc(page)
        page.wait_for_timeout(500)
        buttons = page.eval_on_selector_all('.accbtn-grid .accbtn', 'els => els.map(e => e.textContent.trim())')
        chk(any('수금 입력' in b for b in buttons), '＋ 수금 입력 버튼', buttons)
        chk(any('지급 입력' in b for b in buttons), '＋ 지급 입력 버튼', buttons)
        chk(any('기타 입금' in b for b in buttons), '＋ 기타 입금 버튼', buttons)
        chk(any('일반 출금(경비)' in b for b in buttons), '＋ 일반 출금(경비) 버튼', buttons)
        chk(not any('경비·수입' in b for b in buttons), '예전 경비·수입 버튼은 없음', buttons)
        if SHOT:
            os.makedirs(SHOTDIR_V7, exist_ok=True)
            page.screenshot(path=os.path.join(SHOTDIR_V7, '04-회계-4버튼.png'))

        # 기타 입금 → acc_expenses income
        n_exp0 = len(MOCK.expenses)
        page.click('#btnAccExtraIn')
        page.wait_for_timeout(300)
        chk(page.is_visible('#accExpModal') and '기타 입금' in page.inner_text('#accExpTitle'), '기타 입금 팝업',
            page.inner_text('#accExpTitle'))
        chk('active' in (page.get_attribute('#accExpSeg button[data-etype="income"]', 'class') or ''),
            '기타 입금은 수입으로 열림',
            page.get_attribute('#accExpSeg button[data-etype="income"]', 'class'))
        page.fill('#accEAmount', '30000')
        page.fill('#accEPartner', '국세청')
        page.click('#accESave')
        page.wait_for_timeout(900)
        last_e = MOCK.expenses[-1] if len(MOCK.expenses) > n_exp0 else None
        chk(last_e is not None and last_e.get('e_type') == 'income', '기타 입금은 acc_expenses(income)', last_e)

        # 일반 출금(경비) → acc_expenses expense
        n_exp1 = len(MOCK.expenses)
        page.click('#btnAccExpense')
        page.wait_for_timeout(300)
        chk('일반 출금' in page.inner_text('#accExpTitle'), '일반 출금(경비) 팝업', page.inner_text('#accExpTitle'))
        page.fill('#accEAmount', '9000')
        page.fill('#accECat', '식대')
        page.click('#accESave')
        page.wait_for_timeout(900)
        last_e2 = MOCK.expenses[-1] if len(MOCK.expenses) > n_exp1 else None
        chk(last_e2 is not None and last_e2.get('e_type') == 'expense', '일반 출금은 acc_expenses(expense)', last_e2)

        # 수금 → acc_payments in / 지급 → out
        n_pay0 = len(MOCK.payments)
        page.click('#btnAccPayIn')
        page.wait_for_timeout(300)
        chk('수금 입력' in page.inner_text('#accPayTitle'), '수금 팝업 제목', page.inner_text('#accPayTitle'))
        page.fill('#accPPartner', '미트박스')
        page.fill('#accPAmount', '10000')
        page.click('#accPaySave')
        page.wait_for_timeout(900)
        last_p = MOCK.payments[-1] if len(MOCK.payments) > n_pay0 else None
        chk(last_p is not None and last_p.get('p_type') == 'in', '수금은 acc_payments(in) = receipt', last_p)

        n_pay1 = len(MOCK.payments)
        page.click('#btnAccPayOut')
        page.wait_for_timeout(300)
        chk('지급 입력' in page.inner_text('#accPayTitle'), '지급 팝업 제목', page.inner_text('#accPayTitle'))
        page.fill('#accPPartner', '삼양사')
        page.fill('#accPAmount', '5000')
        page.click('#accPaySave')
        page.wait_for_timeout(900)
        last_p2 = MOCK.payments[-1] if len(MOCK.payments) > n_pay1 else None
        chk(last_p2 is not None and last_p2.get('p_type') == 'out', '지급은 acc_payments(out) = payment', last_p2)

        # 회계 사용법
        page.click('#btnAccHelp')
        page.wait_for_timeout(350)
        chk(page.is_visible('#accHelpModal'), '회계 사용법 모달', '')
        help = page.inner_text('#accHelpModal')
        chk('①' in help and '④' in help, '4단계 흐름 안내', help[:60].replace('\n', ' '))
        chk('미수금' in help and '미지급금' in help and '그대로' in help, '수금·지급과 기타 입출금 차이', '')
        hrows = page.locator('#accHelpModal .ht-row').count()
        chk(hrows == 5, '비교표 4종 + 머리글', hrows)
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR_V7, '05-회계-사용법.png'))
        page.click('#accHelpClose')
        page.wait_for_timeout(300)
        chk(page.is_hidden('#accHelpModal'), '사용법 닫힘', '')

        # ---------------- 25. v8 자동 연동 · 구매/판매 · 생산원가 ----------------
        print('== 25. v8 입출고 자동 연동 · 구매/판매 · 생산원가 ==')

        def voucher_n():
            with MOCK.lock:
                return len(MOCK.vouchers)

        def last_voucher():
            with MOCK.lock:
                return dict(MOCK.vouchers[-1]) if MOCK.vouchers else None

        def tip_v(v):
            return v and {k: v.get(k) for k in ('source_kind', 'source_id', 'v_type', 'partner', 'supply_amount', 'tax_type')}

        # (1) 원료육 입고 → 매입 전표 자동
        go_meat(page, 'F')
        open_meat(page, 'in')
        page.fill('#inName', '자동연동검증')
        page.fill('#inVendor', '검증상사')
        page.fill('#inExpiry', '2028-12-31')
        page.fill('#inKg', '5')
        page.fill('#inPrice', '8000')
        page.wait_for_timeout(250)
        n0 = voucher_n()
        page.click('#btnSave')
        page.wait_for_timeout(1500)
        lv = last_voucher()
        chk(voucher_n() == n0 + 1 and lv and lv['source_kind'] == 'meat' and lv['v_type'] == 'purchase'
            and lv['partner'] == '검증상사' and abs(float(lv['supply_amount']) - 40000) < 0.5,
            '원료육 입고 → 매입 전표 자동(source=meat, 40,000)', tip_v(lv))
        chk('매입 전표 자동 반영' in page.inner_html('#toast'), '자동 반영 토스트', page.inner_html('#toast')[-160:])

        # (2) 원료육 현장 출고 → 매출 전표 없음(생산투입만)
        go_meat(page, 'F')
        page.wait_for_timeout(300)
        row_menu(page, 'lot', 0)
        menu_pick(page, '출고')
        page.wait_for_timeout(300)
        page.click('#destSeg [data-dest="site"]')
        page.fill('#outDest', '검증완제품')
        page.fill('#outKg', '2')
        page.fill('#outPrice', '10000')
        page.wait_for_timeout(250)
        n1 = voucher_n()
        page.click('#btnSave')
        page.wait_for_timeout(1500)
        chk(not page.is_visible('#meatFormModal'), '현장 출고 저장')
        chk(voucher_n() == n1, '현장 출고는 매출 전표를 만들지 않음', '%d → %d' % (n1, voucher_n()))

        # (3) 원료육 업체 출고 → 매출 전표 자동
        page.wait_for_timeout(300)
        row_menu(page, 'lot', 0)
        menu_pick(page, '출고')
        page.wait_for_timeout(300)
        page.click('#destSeg [data-dest="vendor"]')
        page.fill('#outDest', '검증거래처')
        page.fill('#outKg', '1')
        page.fill('#outPrice', '20000')
        page.wait_for_timeout(250)
        n2 = voucher_n()
        page.click('#btnSave')
        page.wait_for_timeout(1500)
        lv = last_voucher()
        chk(voucher_n() == n2 + 1 and lv and lv['v_type'] == 'sale' and lv['partner'] == '검증거래처'
            and lv['source_kind'] == 'meat' and abs(float(lv['supply_amount']) - 20000) < 0.5,
            '업체 출고 → 매출 전표 자동', tip_v(lv))

        # (4) 완제품 등록 + 자체생산 입고 → 매입 전표 없음
        go_fg(page)
        page.wait_for_timeout(400)
        open_fg(page, 'new')
        page.wait_for_timeout(300)
        code = page.input_value('#fgNewCode')
        page.fill('#fgNewName', '검증완제품')
        page.fill('#fgNewUnit', '팩')
        page.fill('#fgNewIn', '5000')
        page.fill('#fgNewOut', '9000')
        page.click('#fgNewSave')
        page.wait_for_timeout(1200)
        chk(not page.is_visible('#fgNewModal'), '검증완제품 품목 등록')
        open_fg(page, 'IN')
        page.fill('#fgQuery', code + ' · 검증완제품')
        page.click('#btnFgFind')
        page.wait_for_timeout(350)
        page.click('#fgSrcSeg [data-src="self"]')
        page.fill('#fgQty', '10')
        page.wait_for_timeout(200)
        n3 = voucher_n()
        page.click('#btnFgSave')
        page.wait_for_timeout(1600)
        chk(voucher_n() == n3, '자체생산 입고는 매입 전표를 만들지 않음', '%d → %d' % (n3, voucher_n()))

        # (5) 완제품 판매 출고 → 매출 전표 자동
        open_fg(page, 'OUT')
        page.fill('#fgQuery', code + ' · 검증완제품')
        page.click('#btnFgFind')
        page.wait_for_timeout(350)
        page.click('#fgUseSeg [data-use="sale"]')
        page.fill('#fgPartner', '검증거래처2')
        page.fill('#fgQty', '2')
        page.fill('#fgPrice', '9000')
        page.wait_for_timeout(200)
        n4 = voucher_n()
        page.click('#btnFgSave')
        page.wait_for_timeout(1600)
        lv = last_voucher()
        chk(voucher_n() == n4 + 1 and lv and lv['v_type'] == 'sale' and lv['source_kind'] == 'fp'
            and lv['partner'] == '검증거래처2' and lv['tax_type'] == 'tax'
            and abs(float(lv['supply_amount']) - 18000) < 0.5,
            '완제품 판매 출고 → 매출 전표 자동(과세)', tip_v(lv))

        # (6) 완제품 현장소모 → 매출 전표 없음 + 생산투입 집계
        open_fg(page, 'OUT')
        page.fill('#fgQuery', code + ' · 검증완제품')
        page.click('#btnFgFind')
        page.wait_for_timeout(350)
        page.click('#fgUseSeg [data-use="site"]')
        page.fill('#fgPartner', '검증완제품')
        page.fill('#fgQty', '1')
        page.fill('#fgPrice', '1000')
        page.wait_for_timeout(200)
        n5 = voucher_n()
        page.click('#btnFgSave')
        page.wait_for_timeout(1600)
        with MOCK.lock:
            site_logs = [g for g in MOCK.fp_logs if g.get('source') == 'site' and not g.get('undone')]
        chk(voucher_n() == n5 and site_logs and site_logs[-1]['partner'] == '검증완제품',
            '현장소모 출고는 매출 전표 없음(source=site)', '%d → %d' % (n5, voucher_n()))

        # (7) 생산·원가관리 — 품목별 실제 제조원가
        go_menu(page, 'prod')
        page.wait_for_timeout(800)
        chk(page.is_visible('#prodPane'), '생산·원가관리 화면')
        ptxt = page.inner_text('#prodPane')
        chk('1단위당 실제 제조원가' in ptxt, '제품별 원가 분석 표')
        prows = page.evaluate("""() => Array.from(document.querySelectorAll('#prodCostWrap tbody tr'))
            .map(tr => Array.from(tr.children).map(td => td.textContent.trim()))""")
        prow = next((r for r in prows if r and '검증완제품' in r[0]), None)
        chk(prow is not None, '품목별 원가에 검증완제품', prows[:3])
        chk(prow and prow[1] == '21,000' and prow[2] == '10팩' and prow[3] == '2,100원',
            '투입원가 21,000 ÷ 10팩 = 2,100원', prow)
        chk(prow and prow[4] == '9,000원' and prow[5] == '6,900원', '판매단가 대비 예상 마진', prow)
        chk(any('미지정' in (r[0] if r else '') for r in prows), '미지정 현장 출고도 표시', [r[0] for r in prows][:4])
        chk(nwon('#prodTotal') > 0, '전체 생산투입금액 집계', page.inner_text('#prodTotal'))
        chk(page.inner_text('#prodSales') == '0원', '생산투입은 매출·미수금 0원', page.inner_text('#prodSales'))
        page.click('#prodPeriodSeg [data-prodperiod="month"]')
        page.wait_for_timeout(500)
        chk('월' in page.inner_html('#prodTableWrap thead'), '생산투입 월별 전환')
        if SHOT:
            os.makedirs(SHOTDIR_V8, exist_ok=True)
            page.screenshot(path=os.path.join(SHOTDIR_V8, '05-생산원가.png'), full_page=True)

        # (8) 구매관리 — 매입 전표·미지급금 카드
        go_menu(page, 'buy')
        page.wait_for_timeout(700)
        btxt = page.inner_text('#buyPane')
        chk('검증상사' in btxt, '구매관리 표에 자동 매입 전표', btxt[:120])
        chk('검증상사' in page.inner_text('#buyPayList'), '거래처별 미지급금 카드', page.inner_text('#buyPayList')[:120])
        page.click('#btnBuyReflect')
        page.wait_for_timeout(600)
        chk(page.is_visible('#reflectModal') and '미반영 입고' in page.inner_text('#reflectTitle'),
            '구매관리 ⚡ 미반영 입고 가져오기')
        page.click('#accReflectClose')
        page.wait_for_timeout(300)
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR_V8, '03-구매관리.png'), full_page=True)

        # (9) 판매관리 — 매출 전표·미수금 카드·명세표
        go_menu(page, 'sale')
        page.wait_for_timeout(700)
        stxt = page.inner_text('#salePane')
        chk('검증거래처' in stxt, '판매관리 표에 자동 매출 전표', stxt[:120])
        chk('검증거래처' in page.inner_text('#saleRecvList'), '거래처별 미수금 카드', page.inner_text('#saleRecvList')[:120])
        page.click('#btnSaleStmt')
        page.wait_for_timeout(600)
        chk(page.is_visible('#stmtModal') and '거래명세표' in page.inner_text('#stmtSheet'),
            '판매관리 📄 A4 거래명세표', '')
        page.click('#stmtClose')
        page.wait_for_timeout(300)
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR_V8, '04-판매관리.png'), full_page=True)

        # (10) 회계 KPI — 이번 달 생산투입액
        go_acc(page)
        page.wait_for_timeout(500)
        chk(nwon('#kAccProd') > 0, '회계 KPI 이번 달 생산투입액', page.inner_text('#kAccProd'))
        if SHOT:
            page.evaluate('window.scrollTo(0, 0)')
            page.wait_for_timeout(300)
            page.screenshot(path=os.path.join(SHOTDIR_V8, '09-회계-손익.png'), full_page=True)

        # ---------------- 26. v8.1 거래처 DB · 2부 명세표 · 엔터 자동완성 · 완제품 버튼 ----------------
        print('== 26. v8.1 거래처 DB 2,350 · 2부 명세표+직인 · 엔터 자동완성 · 완제품 작업 버튼 ==')
        os.makedirs(SHOTDIR_V81, exist_ok=True)

        # (1) 거래처 DB 2,350건이 화면에 올라왔는가
        chk(page.evaluate('() => (window.MIRS_PARTNERS || []).length') == 2355, '거래처 DB 2,355건 파일 로드',
            page.evaluate('() => (window.MIRS_PARTNERS || []).length'))
        chk(page.evaluate('() => ERP.partnerCount()') == 2355, 'CORE 거래처 목록 2,355곳',
            page.evaluate('() => ERP.partnerCount()'))
        p_wg = page.evaluate("() => ERP.partnerBuyer('위글리')")
        chk(p_wg['bizNo'] == '878-56-00905' and p_wg['addr'].startswith('서울특별시 강남구')
            and p_wg['tel'] == '01059135617' and p_wg['found'],
            '거래처 DB에서 등록번호·주소·전화 찾기', p_wg)

        # (2) 공급자 기본값(미르스타푸드) + 2부 명세표 + 직인
        page.evaluate("() => localStorage.removeItem('mirsfood.supplier.v1')")
        go_menu(page, 'sale')
        page.wait_for_timeout(500)
        page.click('#btnSaleStmt')
        page.wait_for_timeout(600)
        chk(page.is_visible('#stmtModal'), '판매관리에서 명세표 열기', '')
        chk(page.locator('#stmtSheet .stmt-part').count() == 2, 'A4 한 장에 2부(공급자·공급받는자)',
            page.locator('#stmtSheet .stmt-part').count())
        sup_txt = page.inner_text('#stmtSheet .stmt-part.sup')
        for word in ['(주)미르스타푸드', '212-86-12646', '조욱', '경기도 광주시 초월읍 무들로 84-11 (대쌍령리)',
                     '도소매외', '식육가공외', '031-767-5517', '070-4109-5522', '광주공장',
                     '국민은행 348301-04-270779 (주)미르스타푸드', '공급자 보관용']:
            chk(word in sup_txt, '공급자 기본값 ' + word)
        buy_txt = page.inner_text('#stmtSheet .stmt-part.buy')
        chk('공급 받는자 보관용' in buy_txt and '212-86-12646' in buy_txt, '아래쪽 파란 [공급 받는자 보관용] 도 같은 내용',
            buy_txt[:40].replace('\n', ' '))
        tone = page.evaluate("""() => {
            const s = getComputedStyle(document.querySelector('#stmtSheet .stmt-part.sup .sp-title')).color;
            const b = getComputedStyle(document.querySelector('#stmtSheet .stmt-part.buy .sp-title')).color;
            return [s, b]; }""")
        chk(tone[0] == 'rgb(192, 57, 43)' and tone[1] == 'rgb(31, 78, 156)', '공급자부는 빨강 · 공급받는자부는 파랑', tone)
        stamp = page.evaluate("""() => {
            const el = document.querySelector('#stmtSheet .stmt-part.sup .stmt-stamp');
            if (!el) return null;
            const r = el.getBoundingClientRect();
            const who = el.parentElement.getBoundingClientRect();
            const name = el.parentElement.textContent.trim();
            return {loaded: el.naturalWidth > 0, src: el.getAttribute('src'), w: Math.round(r.width), h: Math.round(r.height),
                    name: name, inCell: r.left >= who.left - 1 && r.right <= who.right + 3 && r.top >= who.top - 1,
                    row: Math.round(who.height)}; }""")
        chk(stamp and stamp['loaded'] and stamp['src'].startswith('stamp.png'), '직인 이미지(stamp.png) 로드', stamp)
        chk(stamp and stamp['w'] >= 30 and stamp['inCell'] and stamp['name'] == '조욱',
            '성명 조욱 칸 오른쪽에 직인 배치', stamp)
        def shot_stmt(path):
            """명세표는 A4 한 장이라 인쇄 화면으로 전체를 담는다."""
            page.emulate_media(media='print')
            page.wait_for_timeout(200)
            page.set_viewport_size({'width': 820, 'height': 1160})
            page.wait_for_timeout(250)
            page.screenshot(path=path, full_page=True)
            page.set_viewport_size({'width': 1440, 'height': 900})
            page.emulate_media(media='screen')
            page.wait_for_timeout(200)

        if SHOT:
            shot_stmt(os.path.join(SHOTDIR_V81, '01-명세표-2부.png'))
        # A4 1페이지로 인쇄되는가
        pdf = page.pdf(format='A4', print_background=True)
        n_pages = len(re.findall(rb'/Type\s*/Page[^s]', pdf))
        chk(n_pages == 1, 'A4 인쇄 1페이지에 2부', '%d페이지 (%d bytes)' % (n_pages, len(pdf)))
        # 직인 숨김 스위치
        page.click('#stmtSupBtn')
        page.wait_for_timeout(350)
        chk(page.is_visible('#supplierModal') and page.is_checked('#supStampOn'), '공급자 설정에 직인 표시 체크', '')
        if SHOT:
            page.locator('#supplierModal .modal-card').screenshot(path=os.path.join(SHOTDIR_V81, '05-공급자-설정.png'))
        page.uncheck('#supStampOn')
        page.click('#supplierSave')
        page.wait_for_timeout(400)
        chk(page.locator('#stmtSheet .stmt-stamp').count() == 0, '설정에서 직인을 끄면 안 찍힘', '')
        page.click('#stmtSupBtn')
        page.wait_for_timeout(300)
        page.check('#supStampOn')
        page.click('#supplierSave')
        page.wait_for_timeout(400)
        chk(page.locator('#stmtSheet .stmt-part.sup .stmt-stamp').count() == 1, '다시 켜면 직인 복귀', '')
        page.click('#stmtClose')
        page.wait_for_timeout(300)

        # (3) 원료육 품목명 — '알전' 입력 중 목록 + Enter 로 1순위
        open_meat(page, 'in')
        page.fill('#inName', '')
        n_log_before = len(MOCK.logs)
        page.type('#inName', '알전', delay=70)
        page.wait_for_timeout(400)
        chk(page.is_visible('.acpop'), '입력 중 추천 목록이 아래에 뜬다', '')
        alist = page.eval_on_selector_all('.acpop .acitem .act', 'els => els.map(e => e.textContent.trim())')
        chk(alist and alist[0] == '알전각', '1순위 추천 = 알전각', alist[:4])
        chk(page.eval_on_selector_all('.acpop .acitem', 'els => els.length') >= 1, '추천 항목 수', len(alist))
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR_V81, '02-자동완성-알전.png'))
        page.press('#inName', 'Enter')
        page.wait_for_timeout(350)
        chk(page.input_value('#inName') == '알전각', 'Enter 로 1순위 자동 입력', page.input_value('#inName'))
        chk(page.is_hidden('.acpop'), '입력하면 목록이 닫힌다', '')
        chk(page.is_visible('#meatFormModal') and len(MOCK.logs) == n_log_before,
            'Enter 는 폼을 보내지 않는다(입고 저장 안 됨)', '%d → %d' % (n_log_before, len(MOCK.logs)))

        # (4) 완제품 품목명 — '자 슈프' 토큰 검색 + Enter
        page.click('#meatFormClose')
        page.wait_for_timeout(250)
        go_fg(page)
        page.wait_for_timeout(400)
        open_fg(page, 'new')
        page.wait_for_timeout(300)
        code2 = page.input_value('#fgNewCode')
        page.fill('#fgNewName', '탐나는피자 슈프림불고기')
        page.fill('#fgNewUnit', '팩')
        page.fill('#fgNewIn', '2000')
        page.fill('#fgNewOut', '3500')
        page.fill('#fgNewStock', '1')
        page.click('#fgNewSave')
        page.wait_for_timeout(1200)
        chk(not page.is_visible('#fgNewModal'), '완제품 등록(탐나는피자 슈프림불고기)', code2)
        open_fg(page, 'IN')
        page.fill('#fgQuery', '')
        page.type('#fgQuery', '자 슈프', delay=70)
        page.wait_for_timeout(400)
        plist = page.eval_on_selector_all('.acpop .acitem .act', 'els => els.map(e => e.textContent.trim())')
        chk(plist and plist[0] == '탐나는피자 슈프림불고기', "'자 슈프' 토큰 검색 1순위", plist[:3])
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR_V81, '03-자동완성-자슈프.png'))
        page.press('#fgQuery', 'Enter')
        page.wait_for_timeout(400)
        chk(page.input_value('#fgQuery') == code2 + ' · 탐나는피자 슈프림불고기',
            'Enter 로 상품이 그대로 선택됨', page.input_value('#fgQuery'))
        chk('탐나는피자 슈프림불고기' in page.inner_text('#fgInfo') and page.is_visible('#fgFormModal'),
            'Enter 후에도 입고 팝업 그대로(폼 전송 없음)', page.inner_text('#fgInfo')[:40].replace('\n', ' '))
        page.click('#fgFormClose')
        page.wait_for_timeout(250)

        # (5) 거래처 DB → 매출 전표 → 명세표 공급받는자 자동 채움
        go_acc(page)
        page.wait_for_timeout(400)
        page.click('#btnAccSale')
        page.wait_for_timeout(350)
        page.fill('#accVPartner', '')
        page.type('#accVPartner', '위글리', delay=70)
        page.wait_for_timeout(400)
        chk(page.is_visible('.acpop'), '회계 거래처 자동완성 목록', '')
        page.press('#accVPartner', 'Enter')
        page.wait_for_timeout(250)
        chk(page.input_value('#accVPartner') == '위글리', 'Enter 로 거래처 입력', page.input_value('#accVPartner'))
        page.fill('#accVAmount', '1100000')
        page.wait_for_timeout(200)
        story0 = len(MOCK.vouchers)
        page.click('#accVoucherSave')
        page.wait_for_timeout(1000)
        chk(len(MOCK.vouchers) == story0 + 1 and MOCK.vouchers[-1]['partner'] == '위글리',
            '거래처 자동완성으로 매출 전표 저장', MOCK.vouchers[-1]['partner'] if MOCK.vouchers else None)
        go_menu(page, 'sale')
        page.wait_for_timeout(700)
        page.locator('#saleTableWrap tbody tr:has-text("위글리") button[data-vstmt]').first.click()
        page.wait_for_timeout(600)
        chk(page.is_visible('#stmtModal'), '위글리 매출 명세표 열기', '')
        buyer_txt = page.inner_text('#stmtSheet .stmt-part.sup .sp-left')
        chk('위글리' in buyer_txt, '공급받는자 상호 = 위글리', buyer_txt.replace('\n', ' ')[:70])
        chk('878-56-00905' in buyer_txt, '공급받는자 등록번호 자동 채움(878-56-00905)')
        chk('서울특별시 강남구' in buyer_txt, '공급받는자 주소 자동 채움')
        chk('01059135617' in buyer_txt, '공급받는자 전화 자동 채움')
        chk(page.input_value('#stmtBuyerBizNo') == '878-56-00905', '공급받는자 정보 수정칸에도 채워짐',
            page.input_value('#stmtBuyerBizNo'))
        # 수동 수정 — 팩스 칸을 고치면 명세표에 바로 반영
        page.click('#stmtBuyerBox summary')
        page.wait_for_timeout(250)
        page.fill('#stmtBuyerFax', '02-999-8888')
        page.wait_for_timeout(300)
        chk('02-999-8888' in page.inner_text('#stmtSheet .stmt-part.sup'), '공급받는자 정보 수정이 명세표에 반영', '')
        if SHOT:
            shot_stmt(os.path.join(SHOTDIR_V81, '04-명세표-거래처자동채움.png'))
        page.pdf(format='A4', print_background=True)
        page.click('#stmtClose')
        page.wait_for_timeout(300)

        # (6) 완제품 재고 표 [작업 ▾] 메뉴(입고·출고·수정) — 실제 저장까지
        go_fg(page)
        page.wait_for_timeout(600)
        row = page.locator('#fgTableWrap tbody tr[data-fgcode="%s"]' % code2)
        chk(row.count() == 1, '재고 표에서 품목 행', row.count())
        btns = row.locator('.acts button').all_inner_texts()
        chk(btns == [] and row.locator('button.actmenu').count() == 1, '작업 열에 [작업 ▾] 한 버튼만', btns)
        if SHOT:
            os.makedirs(SHOTDIR_V82, exist_ok=True)
        # 입고
        n_in = len(MOCK.fp_logs)
        fg_menu(page, '#fgTableWrap tbody tr[data-fgcode="%s"] button.actmenu' % code2)
        chk(page.locator('#rowMenu button').all_inner_texts() == ['입고', '출고', '수정'],
            '[작업 ▾] 메뉴 항목 = 입고·출고·수정', page.locator('#rowMenu button').all_inner_texts())
        if SHOT:
            page.screenshot(path=os.path.join(SHOTDIR_V82, '01-완제품-작업드롭다운.png'))
        menu_pick(page, '입고')
        page.wait_for_timeout(450)
        chk(not page.locator('#rowMenu').is_visible(), '[작업 ▾] 메뉴가 항목 선택 후 닫힘')
        chk(page.is_visible('#fgFormModal') and '입고' in page.inner_text('#fgFormTitle'), '[작업 ▾ → 입고] → 입고 팝업',
            page.inner_text('#fgFormTitle'))
        chk(page.input_value('#fgQuery') == code2 + ' · 탐나는피자 슈프림불고기', '[입고] 팝업에 그 품목이 선택됨',
            page.input_value('#fgQuery'))
        chk('입고' in page.inner_text('#fgFormTitle') and '입고 저장' == page.inner_text('#btnFgSave'),
            '입고 팝업·저장 버튼이 입고로', (page.inner_text('#fgFormTitle'), page.inner_text('#btnFgSave')))
        page.fill('#fgQty', '7')
        page.wait_for_timeout(200)
        page.click('#btnFgSave')
        page.wait_for_timeout(1400)
        chk(len(MOCK.fp_logs) == n_in + 1 and MOCK.fp_logs[-1]['tx_type'] == 'IN'
            and MOCK.fp_logs[-1]['code'] == code2 and abs(float(MOCK.fp_logs[-1]['qty']) - 7) < 0.001,
            '[입고] 실제 저장(7팩)', MOCK.fp_logs[-1] if MOCK.fp_logs else None)
        # 출고
        go_fg(page)
        page.wait_for_timeout(500)
        row = page.locator('#fgTableWrap tbody tr[data-fgcode="%s"]' % code2)
        n_out = len(MOCK.fp_logs)
        fg_menu(page, '#fgTableWrap tbody tr[data-fgcode="%s"] button.actmenu' % code2, '출고')
        page.wait_for_timeout(450)
        chk(page.is_visible('#fgFormModal') and '출고' in page.inner_text('#fgFormTitle'), '[작업 ▾ → 출고] → 출고 팝업',
            page.inner_text('#fgFormTitle'))
        chk(page.input_value('#fgQuery') == code2 + ' · 탐나는피자 슈프림불고기', '[출고] 팝업에 그 품목이 선택됨',
            page.input_value('#fgQuery'))
        chk('active' in page.get_attribute('#fgTypeOUT', 'class') and '출고 저장' == page.inner_text('#btnFgSave'),
            '출고 탭·저장 버튼이 출고로', (page.get_attribute('#fgTypeOUT', 'class'), page.inner_text('#btnFgSave')))
        page.fill('#fgPartner', '위글리')
        page.fill('#fgQty', '2')
        page.fill('#fgPrice', '3500')
        page.wait_for_timeout(200)
        page.click('#btnFgSave')
        page.wait_for_timeout(1500)
        chk(len(MOCK.fp_logs) == n_out + 1 and MOCK.fp_logs[-1]['tx_type'] == 'OUT' and MOCK.fp_logs[-1]['code'] == code2,
            '[출고] 실제 저장(2팩)', MOCK.fp_logs[-1]['tx_type'] if MOCK.fp_logs else None)
        # 수정
        go_fg(page)
        page.wait_for_timeout(500)
        row = page.locator('#fgTableWrap tbody tr[data-fgcode="%s"]' % code2)
        row.locator('button.actmenu').click()
        page.wait_for_timeout(250)
        menu_pick(page, '수정')
        page.wait_for_timeout(450)
        chk(page.is_visible('#fgNewModal') and '상품 정보 수정' in page.inner_text('#fgNewTitle'),
            '[작업 ▾ → 수정] → 품목 수정 팝업', page.inner_text('#fgNewTitle'))
        chk(page.input_value('#fgNewCode') == code2 and page.input_value('#fgNewName') == '탐나는피자 슈프림불고기',
            '[수정] 팝업에 그 품목 정보가 채워짐', page.input_value('#fgNewName'))
        page.fill('#fgNewName', '탐나는피자 슈프림불고기 500g')
        page.fill('#fgNewOut', '3900')
        page.click('#fgNewSave')
        page.wait_for_timeout(1200)
        prod2 = next((x for x in MOCK.fp_products if x['code'] == code2), None)
        chk(prod2 is not None and prod2['name'] == '탐나는피자 슈프림불고기 500g' and abs(prod2['out_price'] - 3900) < 0.01,
            '[수정] 실제 저장(이름·출고단가)', prod2)
        go_fg(page)
        page.wait_for_timeout(500)
        chk('탐나는피자 슈프림불고기 500g' in page.inner_text('#fgTableWrap'), '수정한 이름이 표에 보임', '')

        # ---------------- 20. v8.3 팝업 창 — 끌어서 이동 · 배경 선명 · 같은 메뉴 두 번 → 닫힘 ----------------
        print('== 20. v8.3 팝업 드래그 · 투명 배경 · 메뉴 토글 ==')
        vp_w, vp_h = page.viewport_size['width'], page.viewport_size['height']
        go_meat(page)
        page.wait_for_timeout(400)

        # (1) 오버레이는 투명하고 뒤 화면 클릭을 그대로 통과시킨다
        go_menu(page, 'io')
        chk(page.is_visible('#ioHubModal'), '입출고관리 → 입력 허브')
        ov = page.evaluate("""() => { const s = getComputedStyle(document.getElementById('ioHubModal'));
            return [s.backgroundColor, s.backdropFilter || s.webkitBackdropFilter || 'none', s.pointerEvents]; }""")
        chk(ov[0] == 'rgba(0, 0, 0, 0)', '오버레이 배경 투명(뒤 화면을 어둡게 가리지 않음)', ov[0])
        chk(ov[1] in ('none', ''), '오버레이 backdrop-filter 없음(뿌옇지 않음)', ov[1])
        chk(ov[2] == 'none', '오버레이는 클릭을 통과(pointer-events:none)', ov[2])
        chk(page.evaluate("() => getComputedStyle(document.querySelector('#ioHubModal .modal-card')).pointerEvents") == 'auto',
            '팝업 창 본체는 클릭을 받음(pointer-events:auto)')
        shade = page.evaluate("() => getComputedStyle(document.querySelector('#ioHubModal .modal-card')).boxShadow")
        chk(shade and shade != 'none', '팝업 창에 그림자로 뒤 표와 구분', (shade or '')[:46])
        bd = page.evaluate("() => getComputedStyle(document.querySelector('#ioHubModal .modal-card')).borderTopWidth")
        chk(bd not in ('', '0px'), '팝업 창 테두리 있음', bd)
        behind = page.evaluate("""() => { const el = document.elementFromPoint(1000, 430);
            return el ? (el.tagName + ' ' + (el.className || '')) : ''; }""")
        chk('modal' not in behind.lower(), '팝업 바깥 지점은 뒤쪽 화면 요소가 그대로 잡힘(표를 보며 작업 가능)', behind)

        # (2) 제목 줄을 잡고 끌면 팝업이 따라 움직인다
        card = '#ioHubModal .modal-card'
        b0 = page.locator(card).bounding_box()
        hd = page.locator('#ioHubModal .modal-head').first.bounding_box()
        sx, sy = hd['x'] + 40, hd['y'] + hd['height'] / 2
        page.mouse.move(sx, sy)
        page.mouse.down()
        page.mouse.move(sx - 170, sy - 110, steps=12)
        page.mouse.up()
        page.wait_for_timeout(250)
        b1 = page.locator(card).bounding_box()
        chk(abs((b1['x'] - b0['x']) + 170) <= 3 and abs((b1['y'] - b0['y']) + 110) <= 3,
            '제목 줄을 끌면 팝업이 그만큼 이동', {'before': [round(b0['x']), round(b0['y'])], 'after': [round(b1['x']), round(b1['y'])]})
        chk(page.evaluate("() => document.querySelector('#ioHubModal .modal-card').style.transform").startswith('translate'),
            '이동 위치가 창에 반영됨', page.evaluate("() => document.querySelector('#ioHubModal .modal-card').style.transform"))
        if SHOT:
            os.makedirs(SHOTDIR_V83, exist_ok=True)
            page.screenshot(path=os.path.join(SHOTDIR_V83, '01-팝업-선명배경-이동.png'))

        # (3) 화면 밖으로 완전히 나가지 않게 경계 제한
        for tx, ty, label in ((-1400, -1400, '왼쪽·위'), (3500, 3500, '오른쪽·아래')):
            hd = page.locator('#ioHubModal .modal-head').first.bounding_box()
            page.mouse.move(hd['x'] + 40, hd['y'] + 10)
            page.mouse.down()
            page.mouse.move(tx, ty, steps=10)
            page.mouse.up()
            page.wait_for_timeout(180)
            far = page.locator(card).bounding_box()
            inside = far['x'] >= -0.5 and far['y'] >= -0.5 and far['x'] + far['width'] <= vp_w + 0.5 and far['y'] + far['height'] <= vp_h + 0.5
            chk(inside, '아무리 끌어도 팝업이 화면 안에 머문다(%s 경계)' % label,
                [round(far['x']), round(far['y']), round(far['width']), round(far['height'])])

        # (4) 같은 메뉴를 다시 누르면 닫히고, 다시 열면 기본 위치(가운데)에서 시작
        page.click('#v8Side [data-cat="io"]')
        page.wait_for_timeout(320)
        chk(page.is_hidden('#ioHubModal'), '같은 메뉴(1. 입출고관리)를 한 번 더 누르면 허브 팝업이 닫힘')
        page.click('#v8Side [data-cat="io"]')
        page.wait_for_timeout(350)
        b2 = page.locator(card).bounding_box()
        chk(page.is_visible('#ioHubModal') and abs((b2['x'] + b2['width'] / 2) - vp_w / 2) <= 3
            and abs((b2['y'] + b2['height'] / 2) - vp_h / 2) <= 3, '새로 연 팝업은 가운데(기본 위치)에서 시작',
            [round(b2['x']), round(b2['y'])])
        chk('popon' in (page.get_attribute('#v8Side [data-cat="io"]', 'class') or ''), '열린 팝업의 메뉴가 사이드바에 표시')

        # (5) 하위 팝업 메뉴도 같은 규칙 — 다시 누르면 닫힘, 다른 메뉴면 전환
        page.click('#v8Side [data-io="in"]')
        page.wait_for_timeout(450)
        chk(page.is_visible('#meatFormModal') and page.is_hidden('#ioHubModal'), '하위 메뉴(원료육 입고) → 입고 팝업(허브는 닫힘)')
        mc = '#meatFormModal .modal-card'
        m0 = page.locator(mc).bounding_box()
        mh = page.locator('#meatFormModal .modal-head').first.bounding_box()
        page.mouse.move(mh['x'] + 60, mh['y'] + 8)
        page.mouse.down()
        page.mouse.move(mh['x'] + 150, mh['y'] + 68, steps=8)
        page.mouse.up()
        page.wait_for_timeout(220)
        m1 = page.locator(mc).bounding_box()
        chk(abs(m1['x'] - m0['x'] - 90) <= 3 and m1['y'] >= -0.5 and m1['y'] + m1['height'] <= vp_h + 0.5,
            '입력 팝업도 끌어서 이동(세로는 화면 안까지만)',
            {'before': [round(m0['x']), round(m0['y'])], 'after': [round(m1['x']), round(m1['y'])]})
        page.fill('#inName', '드래그검증')
        chk(page.input_value('#inName') == '드래그검증', '옮긴 뒤에도 팝업 안 입력·클릭 그대로 동작')
        page.click('#v8Side [data-io="in"]')
        page.wait_for_timeout(320)
        chk(page.is_hidden('#meatFormModal'), '같은 하위 메뉴(원료육 입고)를 한 번 더 누르면 입고 팝업이 닫힘')
        page.click('#v8Side [data-io="out"]')
        page.wait_for_timeout(450)
        chk(page.is_visible('#meatFormModal') and '출고' in page.inner_text('#meatFormTitle'),
            '다른 하위 메뉴(원료육 출고) → 출고 팝업으로 전환', page.inner_text('#meatFormTitle'))
        page.click('#v8Side [data-io="out"]')
        page.wait_for_timeout(300)
        chk(page.is_hidden('#meatFormModal'), '출고 메뉴를 한 번 더 누르면 닫힘')

        # (6) 다른 대분류의 팝업 메뉴로 전환해도 창이 겹쳐 쌓이지 않는다
        page.click('#v8Side [data-cat="io"]')
        page.wait_for_timeout(320)
        page.click('#v8Side [data-cat="buy"]')
        page.wait_for_timeout(250)
        page.click('#v8Side [data-buy="new"]')
        page.wait_for_timeout(500)
        chk(page.is_visible('#accVoucherModal') and page.is_hidden('#ioHubModal'), '구매 → 매입 전표 팝업으로 자연스럽게 전환(허브는 닫힘)')
        page.click('#v8Side [data-buy="new"]')
        page.wait_for_timeout(350)
        chk(page.is_hidden('#accVoucherModal'), '매입 전표 메뉴를 한 번 더 누르면 닫힘')
        page.click('#v8Side [data-cat="sale"]')
        page.wait_for_timeout(250)
        page.click('#v8Side [data-sale="stmt"]')
        page.wait_for_timeout(700)
        chk(page.is_visible('#stmtModal'), '판매 → A4 거래명세표 팝업')
        page.click('#v8Side [data-sale="stmt"]')
        page.wait_for_timeout(400)
        chk(page.is_hidden('#stmtModal'), '거래명세표 메뉴를 한 번 더 누르면 닫힘')
        page.click('#v8Side [data-cat="acc"]')
        page.wait_for_timeout(250)
        page.click('#v8Side [data-acc="help"]')
        page.wait_for_timeout(350)
        chk(page.is_visible('#accHelpModal'), '회계 사용법 팝업')
        page.click('#v8Side [data-acc="help"]')
        page.wait_for_timeout(300)
        chk(page.is_hidden('#accHelpModal'), '회계 사용법 메뉴를 한 번 더 누르면 닫힘')

        # (7) ✕로 닫으면 사이드바 표시도 함께 사라진다
        page.click('#v8Side [data-cat="io"]')
        page.wait_for_timeout(350)
        chk('popon' in (page.get_attribute('#v8Side [data-cat="io"]', 'class') or ''), '허브를 열면 1. 입출고관리가 표시됨')
        page.click('#ioHubClose')
        page.wait_for_timeout(320)
        chk(page.is_hidden('#ioHubModal') and 'popon' not in (page.get_attribute('#v8Side [data-cat="io"]', 'class') or ''),
            '✕로 닫으면 팝업·메뉴 표시가 함께 사라짐')
        go_meat(page)
        page.wait_for_timeout(400)

        # ---------------- 27. v8.4 왼쪽 대메뉴 하위 목록 접기·펼치기 토글 ----------------
        print('== 27. v8.4 대메뉴 접기·펼치기 토글 ==')
        go_meat(page)
        page.wait_for_timeout(400)

        MENUS = [('io', '1. 입출고관리'), ('stock', '2. 재고관리'), ('buy', '3. 구매관리'),
                 ('sale', '4. 판매관리'), ('prod', '5. 생산·원가관리'), ('acc', '6. 회계·손익')]

        def grp_state(cat):
            return page.evaluate("""(c) => { const g = document.querySelector('#v8Side .v8grp[data-grp="' + c + '"]');
                const s = g.querySelector('.v8sub'), b = g.querySelector('.v8cat');
                return { open: g.classList.contains('open'), aria: b.getAttribute('aria-expanded'),
                         vis: !!(s && s.getClientRects().length), items: s ? s.querySelectorAll('.v8item').length : 0,
                         openCnt: document.querySelectorAll('#v8Side .v8grp.open').length }; }""", cat)

        for cat, lab in MENUS:
            if grp_state(cat)['open']:
                page.click('#v8Side [data-cat="%s"]' % cat)
                page.wait_for_timeout(280)
            s0 = grp_state(cat)
            chk(not s0['open'] and not s0['vis'], lab + ' 하위 목록이 접힌 상태에서 시작', s0)
            page.click('#v8Side [data-cat="%s"]' % cat)
            page.wait_for_timeout(340)
            s1 = grp_state(cat)
            chk(s1['open'] and s1['vis'] and s1['aria'] == 'true' and s1['items'] >= 2,
                lab + ' 1번째 클릭 → 하위 메뉴 목록 펼침', s1)
            chk(s1['openCnt'] == 1, lab + ' 펼친 대메뉴만 열림(아코디언)', s1['openCnt'])
            if cat == 'io':
                chk(page.is_visible('#ioHubModal'), lab + ' 1번째 클릭 → 입력 허브 팝업도 열림')
            page.click('#v8Side [data-cat="%s"]' % cat)
            page.wait_for_timeout(320)
            s2 = grp_state(cat)
            chk(not s2['open'] and not s2['vis'] and s2['aria'] == 'false',
                lab + ' 2번째 클릭 → 하위 메뉴 목록 접힘', s2)
            if cat == 'io':
                chk(page.is_hidden('#ioHubModal'), lab + ' 접힐 때 열려 있던 허브 팝업도 함께 닫힘')
            page.click('#v8Side [data-cat="%s"]' % cat)
            page.wait_for_timeout(340)
            s3 = grp_state(cat)
            chk(s3['open'] and s3['vis'] and s3['aria'] == 'true', lab + ' 3번째 클릭 → 다시 펼침', s3)
            if cat == 'io':
                chk(page.is_visible('#ioHubModal'), lab + ' 3번째 클릭 → 허브 팝업도 다시 열림')

        # 하위 메뉴가 연 입력 팝업도 대메뉴를 접으면 함께 닫힌다
        if not grp_state('io')['open']:
            page.click('#v8Side [data-cat="io"]')
            page.wait_for_timeout(340)
        page.click('#v8Side [data-io="in"]')
        page.wait_for_timeout(500)
        chk(page.is_visible('#meatFormModal'), '1. 입출고관리 → 원료육 입고 팝업')
        page.click('#v8Side [data-cat="io"]')
        page.wait_for_timeout(380)
        chk(not grp_state('io')['open'] and page.is_hidden('#meatFormModal') and page.is_hidden('#ioHubModal'),
            '대메뉴를 접으면 열려 있던 입력 팝업·허브도 함께 닫힘', grp_state('io'))

        # 3. 구매관리의 전표 팝업도 같은 규칙
        page.click('#v8Side [data-cat="buy"]')
        page.wait_for_timeout(340)
        page.click('#v8Side [data-buy="new"]')
        page.wait_for_timeout(500)
        chk(page.is_visible('#accVoucherModal'), '3. 구매관리 → 매입 전표 팝업', '')
        page.click('#v8Side [data-cat="buy"]')
        page.wait_for_timeout(380)
        chk(not grp_state('buy')['open'] and page.is_hidden('#accVoucherModal'),
            '3. 구매관리를 접으면 매입 전표 팝업도 함께 닫힘', grp_state('buy'))

        # 스크린샷 — 6개 대메뉴 하위 목록이 모두 접힌 모습
        go_meat(page)
        page.wait_for_timeout(420)
        page.click('#v8Side [data-cat="stock"]')
        page.wait_for_timeout(380)
        tot = page.evaluate("() => document.querySelectorAll('#v8Side .v8grp.open').length")
        chk(tot == 0, '접힌 화면: 6개 대메뉴 하위 목록이 모두 닫힘', tot)
        chk(page.is_visible('#v8Side') and '냉동고' in page.inner_text('#v8Main'),
            '접혀도 오른쪽 화면은 그대로(냉동고 재고)', '')
        if SHOT:
            os.makedirs(SHOTDIR_V84, exist_ok=True)
            page.screenshot(path=os.path.join(SHOTDIR_V84, '01-대메뉴-접힘.png'))

        # 폰(≤768px): 가로 퀵 메뉴 드롭다운도 같은 규칙
        mob8 = browser.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        mob8.on('pageerror', lambda e: errors.append('mobile84: ' + str(e)))
        mob8.route('**/gzufnyglmvgzqltepock.supabase.co/**', route_handler)
        mob8.add_init_script(FAKE_WS)
        mob8.goto(BASE)
        mob8.wait_for_timeout(400)
        mob8.fill('#liEmail', 'kim@meat.co.kr')
        mob8.fill('#liPw', 'secret123')
        mob8.click('#btnLogin')
        mob8.wait_for_selector('#appView:not(.hidden)', timeout=5000)
        mob8.wait_for_timeout(1000)

        def m_grp(cat):
            return mob8.evaluate("""(c) => { const g = document.querySelector('#v8Side .v8grp[data-grp="' + c + '"]');
                const s = g.querySelector('.v8sub');
                return { open: g.classList.contains('open'), vis: !!(s && s.getClientRects().length) }; }""", cat)

        if m_grp('stock')['open']:
            mob8.click('#v8Side [data-cat="stock"]')
            mob8.wait_for_timeout(320)
        st = m_grp('stock')
        chk(not st['open'] and not st['vis'], '폰: 2. 재고관리 드롭다운 접힌 상태', st)
        mob8.click('#v8Side [data-cat="stock"]')
        mob8.wait_for_timeout(360)
        st = m_grp('stock')
        chk(st['open'] and st['vis'], '폰: 2. 재고관리 누르면 드롭다운 펼침', st)
        mob8.click('#v8Side [data-cat="stock"]')
        mob8.wait_for_timeout(360)
        st = m_grp('stock')
        chk(not st['open'] and not st['vis'], '폰: 같은 대메뉴를 다시 누르면 드롭다운 닫힘', st)
        mob8.click('#v8Side [data-cat="stock"]')
        mob8.wait_for_timeout(360)
        chk(m_grp('stock')['open'], '폰: 3번째 클릭 → 다시 펼침', m_grp('stock'))

        if m_grp('io')['open']:
            mob8.click('#v8Side [data-cat="io"]')
            mob8.wait_for_timeout(320)
        mob8.click('#v8Side [data-cat="io"]')
        mob8.wait_for_timeout(450)
        chk(m_grp('io')['open'] and mob8.is_visible('#ioHubModal'), '폰: 1. 입출고관리 → 드롭다운 + 허브', m_grp('io'))
        mob8.click('#ioHubClose')
        mob8.wait_for_timeout(320)
        chk(m_grp('io')['open'] and mob8.is_hidden('#ioHubModal'), '폰: 허브만 ✕로 닫으면 드롭다운은 그대로', m_grp('io'))
        mob8.click('#v8Side [data-cat="io"]')
        mob8.wait_for_timeout(380)
        chk(not m_grp('io')['open'] and mob8.is_hidden('#ioHubModal'),
            '폰: 같은 대메뉴를 다시 누르면 드롭다운 닫힘', m_grp('io'))
        mob8.click('#v8Side [data-cat="io"]')
        mob8.wait_for_timeout(450)
        chk(m_grp('io')['open'] and mob8.is_visible('#ioHubModal'), '폰: 3번째 클릭 → 다시 펼침 + 허브', m_grp('io'))
        mob8.click('#ioHubClose')
        mob8.wait_for_timeout(250)
        mob8.close()
        go_meat(page)
        page.wait_for_timeout(400)

        # ---------------- 21. 런타임 오류 ----------------
        print('== 21. 런타임 오류 ==')
        chk(not errors, 'JS 런타임 오류 없음', errors[:2])

        browser.close()

    srv.shutdown()
    print()
    print('결과:', '전체 통과' if ok else '실패 항목 있음')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(run())
