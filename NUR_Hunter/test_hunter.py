import tempfile,unittest,time
from unittest.mock import patch
from datetime import datetime
import hunter as h
class Test(unittest.TestCase):
 def setUp(self):
    self.folder=tempfile.TemporaryDirectory()
    self.addCleanup(self.folder.cleanup)
    h.DB=h.Path(self.folder.name)/"test.db"
    h.init()
 def test_matches(self):
    for s,v in zip(["Нужен сайт","Нужны слайды","Telegram bot kerak","Нужен Python","Ищу монтажера","Нужен дизайнер","Ищем разработчика приложений","Excel jadval kerak"],h.RULES):
        self.assertIn(v,h.classify(s,h.DEFAULT))
    for s in ["Нужен сайт, исполнитель найден","Ищу работу Python","Привет","#bajarildi сайт kerak"]:
        self.assertFalse(h.classify(s,h.DEFAULT))
 def test_feed(self):
    f=h.Feed()
    f.feed(f'<div data-post="work/30"><div class="tgme_widget_message_text js-message_text">Нужен <b>сайт</b><br>на заказ</div><time datetime="{datetime.now().isoformat()}"></time></div>')
    self.assertEqual(f.posts[0][-1],'Нужен сайт\nна заказ')
    for n in (1,0):self.assertEqual(h.ingest('work',f.posts,h.DEFAULT),n)
    self.assertEqual(h.ingest('work',[['work/32','2020-01-01','Нужен дизайн']],h.DEFAULT),0)
    with patch.object(h,'bot') as b,patch.object(h.time,'sleep'):
        h.cfg=dict(h.cfg,chat=123)
        h.notify(h.cfg);h.notify(h.cfg)
        b.assert_called_once()
 def test_save(self):
    h.update(dict(channels="@orders ORDERS",categories=['Excel'],interval=10,exclude="офис"))
    h.init()
    self.assertEqual(h.cfg['channels'],['orders'])
    self.assertEqual(h.cfg['interval'],60)
    self.assertFalse(h.classify("Нужен Excel в офис",h.cfg))
 def test_pair(self):
    with patch.object(h,'bot',return_value=[dict(message=dict(text=h.code,date=time.time(),chat=dict(type='private',id=88)))]):
        h.update({'token':'123:'+'a'*30})
        self.assertEqual(h.cfg['chat'],88)
        h.update({'disconnect':1})
        self.assertFalse(h.cfg['token'])
if __name__=='__main__':unittest.main()
