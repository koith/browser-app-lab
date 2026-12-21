import unittest
from collections import Counter
from discovery_campaign import model_queries, extract, metadata, run, Reader

class Fixture:
    def __init__(self): self.status=Counter(); self.calls=[]
    def get(self,url,allowed):
        self.calls.append(url)
        return {'https://catalog.example/list':'<li>Jane Example North Wind photobook Vol. 21 2025-02-01</li><li>Other Person photobook Vol. 32</li>',
                'https://publisher.example/a':'<h1>Jane Example North Wind photobook Vol. 21 2025-02-01</h1>',
                'https://publisher.example/b':'<h1>Jane Example South Wind photobook Vol. 22</h1>',
                'https://publisher.example/c':'<h1>Jane Example East Wind photobook Vol. 23</h1>'}.get(url)
    def search(self,q):
        if 'North Wind' in q and q.startswith('"Jane Example"'): return [('https://publisher.example/b','South Wind'),('https://publisher.example/a','North Wind'),('https://catalog.example/file.jpg','ignored')]
        if 'South Wind' in q: return [('https://publisher.example/c','East Wind')]
        return []

class DiscoveryTest(unittest.TestCase):
    def test_unknown_and_three_rounds(self):
        names={'m':['Jane Example','ジェーン']}; sources=[{'model':'m','tier':'third_party_catalogue','url':'https://catalog.example/list'},{'model':'m','tier':'official','url':'https://publisher.example/home'}]
        reader=Fixture(); data=run(names,{'m':[]},sources,reader,budget=24)
        self.assertEqual([r['new_candidates'] for r in data['stages']],[1,1,1])
        self.assertEqual(data['summary']['new_candidates'],3)
        self.assertEqual(data['summary']['new_candidates_confirmed'],3)
        self.assertEqual(data['summary']['new_photos'],0)
        self.assertNotIn('https://catalog.example/file.jpg',reader.calls)
        self.assertEqual(run(names,{'m':[]},sources,Fixture(),data)['summary']['new_candidates'],0)
    def test_known_and_language_terms(self):
        self.assertEqual(len(model_queries(['Jane Example','ジェーン'])),8)
        self.assertEqual(metadata('DJAWA Vol. 17 2024-03-01'),{'publisher':'DJAWA','issue_number':'17','date':'2024-03-01'})
        self.assertEqual(extract('<li>Another Person photobook Vol. 17</li>',['Jane Example']),[])
        reader=Reader();self.assertIsNone(reader.get('https://publisher.example/photo.jpg',{'publisher.example'}))

    def test_observed_get_form_only(self):
        reader=Reader()
        reader.register_forms('m','https://publisher.example/catalog', '<form method="get" action="/search"><input name="q" type="search"></form><form method="post" action="/private"><input name="q"></form><form action="https://other.example/search"><input name="q"></form>')
        self.assertEqual(reader.forms_by_model['m'],[('https://publisher.example/search','q')])
        seen=[]
        def get(url,allowed):
            seen.append(url);reader.status['ok']+=1
            return '<a href="/works/wind">North Wind</a><a href="https://other.example/works/wind">North Wind</a>'
        reader.get=get
        self.assertEqual(reader.internal_search('m','North Wind'),[('https://publisher.example/works/wind','North Wind')])
        self.assertEqual(reader.internal_http,1)
        self.assertEqual(len(seen),1)

if __name__=='__main__': unittest.main()
