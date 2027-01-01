# SPDX-License-Identifier: GPL-3.0-or-later
"""Per-user desktop data and typed local replies. Output data never becomes input actions."""
import copy
import json
import math
import re
from pathlib import Path
import documents
from desk_rules import call, evaluate, flags, normalize, nu, program

STYLES=('Balanced','Brief','Steps','Example')
TOPICS=('General','How-to','Knowledge','Creative','Code')
EDITABLE=('Personal','Learn')
DEFAULT={'pins':[], 'notes':[], 'weights':{}, 'answers':{}, 'edits':{}, 'previous':{},
         'paused':False, 'media':[], 'routines':{}, 'voice':False, 'library':{}, 'groups':{}}


def check_plain(text,size):
    if not isinstance(text,str) or len(text)>size or '\x00' in text or len(text.encode())>4096:
        raise ValueError('Use shorter plain text.')
    return text


def vec(seq,minimum,maximum):
    if type(seq) is not list or len(seq)!=4 or not all(type(v) in (float,int) and math.isfinite(v)
        and minimum<=v<=maximum for v in seq):raise ValueError('Style scores are outside the allowed range.')
    return seq


def probabilities(result):
    if len(result)!=5 or type(result[0]) is not int or not 0<=result[0]<4:
        raise ValueError('Choose a style between 0 and 3.')
    scores=vec(result[1:],0,1)
    if abs(sum(scores)-1.)>1e-5 or scores[result[0]] != max(scores):raise ValueError('Invalid style prediction.')
    return result[0],scores


def personal_answer(result):
    if len(result)!=2 or not all(isinstance(s,str) for s in result):
        raise ValueError('Personal.nu must print guidance and a reply.')
    return check_plain(result[0],1000),check_plain(result[1],2000)


def default_source(name):
    data=program(name)
    if name=='Personal':
        data=data.replace('on this phone','on this computer')
    return data


def test_rule(name,src):
    if name not in EDITABLE or not isinstance(src,str) or not 0<len(src.encode())<=12288:
        raise ValueError('Choose Personal.nu or Learn.nu and use up to 12 KiB.')
    src=nu.notation(src,False)
    blob=nu.compile_text(src)
    if nu.compile_text(nu.notation(src,True))!=blob:raise ValueError('Symbol mismatch.')
    if name=='Personal':
        for q in ('who are you','how do you learn','test 123','a question about code'):
            personal_answer(evaluate(src,q,'General',0,'Test reply style',limit=3200))
    else:
        for weights in ([0]*4,[1.,-.3,3.,.24],[-4.,4.,0.,.1]):
            probabilities(evaluate(src,0,*weights,0,limit=3200))
            for rating in (1,2):
                for i in range(4):vec(evaluate(src,rating,*weights,i,limit=3200),-4,4)
    return src,len(blob)


class Profile:
    def __init__(self,path):
        self.path=Path(path)
        self.data=copy.deepcopy(DEFAULT)
        self.issue=''
        self.last_vote=None
        if not self.path.exists():return
        try:
            if self.path.is_symlink():raise ValueError('Linked settings')
            data=json.loads(documents.read_source(self.path,2*1024*1024))
            if not isinstance(data,dict):raise ValueError('Invalid settings')
            for k,default in DEFAULT.items():
                if type(data.get(k,default)) is not type(default):raise ValueError('Invalid '+k)
            d={**self.data,**{k:v for k,v in data.items() if k in DEFAULT}}
            for k,cap in [('pins',12),('notes',50),('weights',5),('answers',64),('media',200),('routines',32),('groups',10)]:
                if len(d[k])>cap:raise ValueError(k)
            for x in d['pins']+d['notes']:check_plain(x,320)
            for q,a in d['answers'].items():check_plain(q,240);check_plain(a,2000)
            for title,code in d['routines'].items():
                check_plain(title,40)
                if type(code) is not str or len(code.encode())>12288:raise ValueError('Invalid routine')
            for title,cards in d['groups'].items():
                check_plain(title,24)
                if not isinstance(cards,list) or len(cards)>60:raise ValueError('Invalid group')
                for x in cards:check_plain(x,80)
            for name in ('edits','previous'):
                for key,source in d[name].items():test_rule(key,source)
            for k,w in d['weights'].items():
                if k not in TOPICS:raise ValueError('Unknown style')
                vec(w,-4,4)
            self.data=d
        except (ValueError,OSError,TypeError,KeyError,IndexError,ArithmeticError,RuntimeError) as e:
            self.issue='Home settings could not be loaded. The file is preserved. Changes will last for this session.'

    def set(self,key,value):
        if key not in DEFAULT or type(value) is not type(DEFAULT[key]):raise ValueError('Unknown setting')
        self.save(**{key:value})

    def save(self,**changes):
        revised={**self.data,**changes}
        data=(json.dumps(revised,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode()
        if len(data)>2*1024*1024:raise ValueError('Remove a saved item before adding more.')
        if not self.issue:
            self.path.parent.mkdir(exist_ok=True,parents=True,mode=0o700)
            documents.replace_document(self.path,data)
        self.data=revised

    def toggle_pin(self,key):
        row=self.data['pins'][:]
        if key in row:row.remove(key)
        elif len(row)>=12:raise ValueError('Remove one of the twelve shortcuts first.')
        else:row.append(check_plain(key,80))
        self.set('pins',row)

    def source(self,name):
        return self.data['edits'].get(name) or default_source(name)

    def apply(self,name,text):
        src,_=test_rule(name,text)
        self.save(edits={**self.data['edits'],name:src},previous={**self.data['previous'],name:self.source(name)})

    def undo_edit(self,name):
        if name not in self.data['previous']:raise ValueError('Nothing to undo.')
        previous=self.data['previous'].copy()
        edits={**self.data['edits'],name:previous.pop(name)}
        self.save(edits=edits,previous=previous)

    def learn_answer(self,q,a):
        key=check_plain(normalize(q),240)
        value=check_plain(a.strip(),2000)
        if not key or not value:raise ValueError('Write a question and a reply.')
        data=self.data['answers'].copy()
        if len(data)>=64 and key not in data:raise ValueError('Remove an earlier answer first.')
        data[key]=value
        self.set('answers',data)

    def predict(self,q):
        topic=call('Mind',0,*flags('Mind',q))[0]
        weights=self.data['weights'].get(topic,[0.]*4)
        style,scores=probabilities(evaluate(self.source('Learn'),0,*weights,0,limit=3200))
        hint=call('Mind',1,style)[0]
        key=normalize(q)
        guidance,answer=personal_answer(evaluate(self.source('Personal'),key,topic,style,hint,limit=3200))
        remembered=self.data['answers'].get(key,answer)
        trace=['Mind.nu selected '+topic,'Learn.nu chose '+STYLES[style],
               'Matched a saved reply' if key in self.data['answers'] else
               'Personal.nu returned a reply' if answer else 'Local model requested']
        return dict(topic=topic,style=style,scores=scores,answer=remembered,
                    guidance=call('Desktop',1,guidance)[0],trace=trace)

    def vote(self,topic,style,negative=False):
        if topic not in TOPICS or style not in range(4):raise ValueError('Invalid style.')
        if self.data['paused']:raise ValueError('Feedback is paused in Learning & code.')
        before=self.data['weights'].copy()
        weights=before.get(topic,[0.]*4)
        scores=vec(evaluate(self.source('Learn'),2 if negative else 1,*weights,style,limit=3200),-4.,4.)
        probabilities(evaluate(self.source('Learn'),0,*scores,0,limit=3200))
        self.set('weights',{**before,topic:scores})
        self.last_vote=before
        return scores

    def undo_vote(self):
        if self.last_vote is None:raise ValueError('No rating to undo this session.')
        self.set('weights',self.last_vote)
        self.last_vote=None
