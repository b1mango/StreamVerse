from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import douyin_bridge as d
import httpx


class DouyinRequestTests(unittest.IsolatedAsyncioTestCase):
    async def test_detail_uses_minimal_parameters_and_open_platform_headers(self):
        def handle(request):
            self.assertEqual(dict(request.url.params), {'aid': '6383', 'version_code': '290100', 'version_name': '29.1.0', 'aweme_id': '123'})
            self.assertEqual(request.headers['origin'], 'https://open.douyin.com')
            self.assertEqual(request.headers['referer'], 'https://open.douyin.com/')
            self.assertEqual(request.headers['uifid'], 'test-id')
            return httpx.Response(200, json={'status_code': 0, 'aweme_detail': {'aweme_id': '123'}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle),
                                    headers=d.douyin_web_headers('x=1;UIFID=test-id')) as client:
            await d.fetch_one_video_fast(client, '123')

    async def test_rejects_empty_wrong_target_and_business_errors(self):
        for payload in ({}, {'aweme_detail': {'aweme_id': 'other'}}, {'status_code': 4}):
            async with httpx.AsyncClient(transport=httpx.MockTransport(
                    lambda request: httpx.Response(200, json=payload))) as client:
                with self.assertRaises(RuntimeError):
                    await d.fetch_one_video_fast(client, '123')

    async def test_profile_preserves_pagination_after_transient_403(self):
        requests = []
        def handle(request):
            requests.append(request)
            if len(requests) == 1:
                return httpx.Response(403, text='Blocked by ArgusSecurityPlugin Signature Not Found')
            params = dict(request.url.params)
            self.assertTrue(params.pop('X-Bogus'))
            self.assertEqual(params, {
                'aid': '6383', 'version_code': '290100', 'version_name': '29.1.0', 'sec_user_id': 'author', 'max_cursor': '987', 'count': '20'})
            return httpx.Response(200, json={'status_code': 0, 'aweme_list': [{'aweme_id': '2'}],
                                          'max_cursor': 876, 'has_more': True})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            with patch.object(d.asyncio, 'sleep', new=AsyncMock()):
                result = await d._fetch_user_posts_fast(client, 'author', 987)
        self.assertEqual(result['max_cursor'], 876)
        self.assertEqual(len(requests), 2)

    async def test_403_is_not_reported_as_timeout_or_leaks_signed_url(self):
        async with httpx.AsyncClient(transport=httpx.MockTransport(
                lambda request: httpx.Response(403))) as client:
            with self.assertRaisesRegex(RuntimeError, 'HTTP 403') as error:
                await d.fetch_one_video_fast(client, '123')
            self.assertNotIn('超时', str(error.exception))
            self.assertNotIn('https://', str(error.exception))


    async def test_post_list_is_signed_over_the_exact_query(self):
        def handle(request):
            query = request.url.query.decode()
            unsigned, _, signature = query.rpartition('&X-Bogus=')
            self.assertTrue(unsigned.startswith('aid=6383&version_code=290100'))
            self.assertEqual(len(signature), 28)
            return httpx.Response(200, json={'status_code': 0, 'aweme_list': []})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle),
                                    headers=d.douyin_web_headers('x=1')) as client:
            await d._fetch_user_posts_fast(client, 'author', 0)

    async def test_detail_stays_unsigned(self):
        def handle(request):
            self.assertNotIn('X-Bogus', request.url.params)
            return httpx.Response(200, json={'status_code': 0, 'aweme_detail': {'aweme_id': '1'}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            await d.fetch_one_video_fast(client, '1')


def write_cookie_file(directory: Path, rows: list[tuple[str, str, int]]) -> Path:
    path = directory / 'douyin.cookies.txt'
    path.write_text('\n'.join(
        f'.douyin.com\tTRUE\t/\tTRUE\t{expires}\t{name}\t{value}' for name, value, expires in rows
    ), 'utf-8')
    return path


class DouyinLoginStateTests(unittest.IsolatedAsyncioTestCase):
    def test_session_cookie_expiry(self):
        with tempfile.TemporaryDirectory() as tmp:
            now = 2_000_000_000
            expired = write_cookie_file(Path(tmp), [('sessionid', 'a', now - 1), ('ttwid', 'b', now + 99)])
            self.assertFalse(d.has_current_login_cookie(expired, now=now))
            current = write_cookie_file(Path(tmp), [('sessionid_ss', 'a', now + 1)])
            self.assertTrue(d.has_current_login_cookie(current, now=now))
            browser_session = write_cookie_file(Path(tmp), [('sessionid', 'a', 0)])
            self.assertTrue(d.has_current_login_cookie(browser_session, now=now))
            self.assertFalse(d.has_current_login_cookie(None))

    async def test_profile_with_expired_login_reports_auth_error_before_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            cookie_file = write_cookie_file(Path(tmp), [('sessionid', 'a', 1)])
            with patch.object(d, 'DouyinWebCrawler') as crawler:
                with self.assertRaisesRegex(RuntimeError, '登录态已失效'):
                    await d.analyze_profile('https://www.douyin.com/user/x', cookie_file, 40)
            crawler.assert_not_called()

    async def test_guest_pagination_failure_reports_auth_error(self):
        pages = [{'status_code': 0, 'aweme_list': [{'aweme_id': '1'}], 'has_more': 1,
                  'max_cursor': 5, 'not_login_module': {'guide_login_tip_exist': True}}]
        async def fake_posts(client, sec_user_id, max_cursor, count=20):
            if pages:
                return pages.pop(0)
            raise RuntimeError('抖音主页未返回作品列表，请稍后重试。')
        crawler = AsyncMock()
        crawler.get_sec_user_id.return_value = 'author'
        crawler.get_douyin_headers.return_value = {'proxies': None}
        with tempfile.TemporaryDirectory() as tmp:
            cookie_file = write_cookie_file(Path(tmp), [('sessionid', 'a', 0)])
            with patch.object(d, 'DouyinWebCrawler', return_value=crawler), \
                 patch.object(d, 'fetch_web_json', new=AsyncMock(return_value={'user': {'nickname': 'n'}})), \
                 patch.object(d, '_fetch_user_posts_fast', new=fake_posts), \
                 patch.object(d, 'build_asset_from_detail', return_value={'id': '1'}):
                with self.assertRaisesRegex(RuntimeError, '登录态已失效'):
                    await d.analyze_profile('https://www.douyin.com/user/x', cookie_file, 40)


class DouyinDescriptionTests(unittest.TestCase):
    def test_recovers_complete_caption_instead_of_removing_warning(self):
        self.assertEqual(d.extract_description({
            'desc': '标题 正文……版本过低，升级后可展示全部信息',
            'item_title': '标题', 'caption': '正文 #话题一 #话题二',
        }), '标题 正文 #话题一 #话题二')

    def test_preserves_normal_description_and_does_not_duplicate_title(self):
        self.assertEqual(d.extract_description({'desc': '完整原文', 'caption': '其他'}), '完整原文')
        self.assertEqual(d.extract_description({
            'desc': '……版本过低，升级后可展示全部信息',
            'item_title': '标题', 'caption': '标题 正文',
        }), '标题 正文')

    def test_does_not_claim_recovery_without_full_content(self):
        desc = '正文……版本过低，升级后可展示全部信息'
        self.assertEqual(d.extract_description({'desc': desc}), desc)
