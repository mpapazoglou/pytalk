#!/usr/bin/env python3
import readline
from textual.app import App
from textual.widgets import RichLog, Input
from textual.validation import Function
from textual.message import Message
from textual.binding import Binding
import os
import json
import socket
import struct
import time
import argparse

BUFSIZE = 4000

class TalkApp(App):

    BINDINGS = [
        Binding('up','history("up")','Up'),
        Binding('down','history("down")','Down'),
    ]

    def __init__(self,myname=None,mcast_group='224.1.1.1',mcast_port=8181,ttl=10):

        App.__init__(self)
        if myname is None:
            myname = os.getenv('USER')
        self.myname = myname
        self.max_message_size = BUFSIZE - 27 - len(myname)

        self.mcast_group = mcast_group
        self.mcast_port = mcast_port

        self.sender = socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP)
        ttl_bin = struct.pack('@i',ttl)
        self.sender.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_TTL,ttl_bin)

        self.receiver = socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP)
        self.receiver.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        self.receiver.bind(('',mcast_port))
        group_bin = socket.inet_pton(socket.AF_INET,mcast_group)
        mreq = group_bin + struct.pack('=I',socket.INADDR_ANY)
        self.receiver.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,mreq)
        self.active = True
        self.history = []
        self.max_history = 100
        self.current = 0

    def compose(self):
        yield RichLog(highlight=True,markup=True)
        yield Input('',type='text',validate_on=['submitted'],
                    validators=[Function(self.text_input)])

    def text_input(self,value):
        
        if value=='/help':
            self.query_one(RichLog).write('press [bold]ctrl-q[/bold] to quit')

        else:
            if len(value)>self.max_message_size:
                value = value[:self.max_message_size]

            self.history.append(value)
            if len(self.history)>self.max_history:
                self.history.pop(0)
            self.current = 0 

            s = json.dumps({'name': self.myname, 'message': value}).encode('utf-8')
            self.sender.sendto(s,(self.mcast_group,self.mcast_port))
        self.query_one(Input).clear()

    def listener(self):
        goflag = True
        while goflag:
            s = self.receiver.recv(BUFSIZE).decode()
            if (not self.active):
                goflag = False
            self.call_from_thread(self.receive_message,s)

    def on_mount(self):
        self.query_one(RichLog).can_focus=False
        self.query_one(Input).focus()
        self.worker = self.run_worker(self.listener,thread=True)
        self.text_input(['Hello'])

    def receive_message(self,message):
        if (message is not None):
            msg = json.loads(message)
            if msg['name']==self.myname:
                t0 = '[bold blue]%s'%(msg['name'])
            else:
                t0 = '[green]%s'%(msg['name'])
            try:
                self.query_one(RichLog).write('%s: %s'%(t0,msg['message']))
            except:
                self.query_one(RichLog).markup = False
                self.query_one(RichLog).write('%s: %s'%(t0,msg['message']))
                self.query_one(RichLog).markup = True
    

    def action_quit(self):
        self.active = False
        self.text_input('[Bye]')
        time.sleep(.1)
        self.exit()

    def action_history(self,action):
        if action=='up':
            if self.current>(-len(self.history)):
                self.current -= 1
        elif action=='down':
            if self.current<0:
                self.current += 1

        self.query_one(Input).clear()
        if self.current<0:
            self.query_one(Input).insert_text_at_cursor(self.history[self.current])
        

def pytalk():
    aparser = argparse.ArgumentParser(description='Simple text-based chat/talk application')
    aparser.add_argument('--name',type=str,default=None,help='User name [$USER]')
    aparser.add_argument('--ttl',type=int,default=10,help='TTL [10]')
    aparser.add_argument('--addr',type=str,default='224.1.1.1',help='multicast group [224.1.1.1]')
    aparser.add_argument('--port',type=int,default=8181,help='port [8181]')
    cmd = aparser.parse_args()
    app = TalkApp(myname=cmd.name,mcast_group=cmd.addr,mcast_port=cmd.port,ttl=cmd.ttl)
    app.run()

if __name__=='__main__':
    pytalk()
