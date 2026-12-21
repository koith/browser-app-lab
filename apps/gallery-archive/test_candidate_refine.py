import unittest
from candidate_refine import classify,index_known,candidate_key,publisher_number,title_valid
from discovery_campaign import extract, model_queries
from discovery_search_api import reserve,SearchAPI

class RefineTest(unittest.TestCase):
    def test_metadata_match_and_local_number(self):
        aliases=['Jane Example','ジェーン']
        idx=index_known([{'title':'DJAWA North Wind Vol. 2'},{'title':'ArtGravia Vol.639 Jane Example'}],aliases)
        self.assertEqual(classify('NO.051 DJAWA Photo Jane Example North Wind Vol.2 【97P】',aliases,idx),'existing_title')
        self.assertEqual(classify('NO.012 ArtGravia Vol.639 Jane Example [118P 1.13GB]',aliases,idx),'existing_issue')
        self.assertIsNone(publisher_number('NO.051 DJAWA North Wind'))
        self.assertEqual(classify('NO.051 DJAWA South Wind Vol.2',aliases,idx),'candidate')
        self.assertNotEqual(candidate_key('North Wind Vol.2',aliases),candidate_key('North Wind Vol.3',aliases))
        self.assertFalse(title_valid('Jane Example 写真作品合集(持续更新)',aliases))
        self.assertFalse(title_valid('Jane Example '+('explains this profile ' * 20),aliases))
    def test_catalogue_suffix_noise(self):
        ns=['Jane Example']; idx=index_known([{'title':'North Wind Part 2'},{'title':'South Wind (Summer)'},{'title':'East Wind Ver B'},{'title':'West Wind'}],ns)
        self.assertEqual(classify('NO.043 North Wind Part 2 【139P1V】',ns,idx),'existing_title')
        self.assertEqual(classify('NO.040 North Wind 【343P1V】',ns,idx),'ambiguous_edition')
        self.assertEqual(classify('NO.042 South Wind 【54P】',ns,idx),'existing_title')
        self.assertEqual(classify('作品编号38：DJAWA Photo Jane Example East Wind Ver B',ns,idx),'existing_title')
        self.assertEqual(classify('NO.003 West Wind i 【120P】',ns,idx),'ambiguous_edition')
    def test_list_aliases_and_context(self):
        aliases=['Jane Example','ゆい','沈慧圣']
        self.assertEqual(len(model_queries(aliases)),12)
        self.assertTrue(extract('<li>ゆい NO.12 DJAWA North Wind</li>',aliases))
        self.assertTrue(extract('<li>NO.12 DJAWA North Wind</li>',aliases,dedicated=True))
        self.assertFalse(extract('<li>NO.12 DJAWA North Wind</li>',aliases))
    def test_optional_quota_and_cache(self):
        s,n=reserve({},'2026-12-21',20,True);self.assertEqual(n,20)
        self.assertEqual(reserve(s,'2026-12-21',20,True)[1],0)
        self.assertEqual(reserve(s,'2026-12-22',20,True)[1],20)
        self.assertEqual(reserve({},'2026-12-21',20,False)[1],0)
        calls=[]
        def transport(q,d):
            calls.append(q);return [('https://publisher.example/book','North Wind'),('https://outside.example/book','Other')]
        api=SearchAPI({},1,{'TAVILY_API_KEY':'fake'},transport)
        expected=[('https://publisher.example/book','North Wind')]
        self.assertEqual(api.search('a',{'publisher.example'}),expected)
        self.assertEqual(api.search('a',{'publisher.example'}),expected)
        self.assertEqual(api.search('b',{'publisher.example'}),[])
        self.assertEqual(len(calls),1)
        offline=SearchAPI({'api_cache':api.cache},0,{},transport)
        self.assertEqual(offline.search('a',{'publisher.example'}),expected)
        self.assertEqual(offline.search('b',{'publisher.example'}),[])
        self.assertEqual(len(calls),1)

if __name__=='__main__':unittest.main()
