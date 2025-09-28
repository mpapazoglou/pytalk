#!/usr/bin/env python3
from textual.app import App
from textual.widgets import RichLog, Input
from textual.validation import Function
from textual.message import Message
import os
import json
import socket
import struct
import time
import argparse

BUFSIZE = 4000

class TalkApp(App):

    def __init__(self,myname=None,mcast_group='224.1.1.1',mcast_port=8181,ttl=10):

        App.__init__(self)
        if myname is None:
            myname = os.getenv('USER')
        self.myname = myname
        self.max_message_size = BUFSIZE - 27 - len(myname)

        self.mcast_group = mcast_group
        self.mcast_port = mcast_port
        self.sock = socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP)
        self.sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        self.sock.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_TTL,ttl)
        self.sock.bind((mcast_group,mcast_port))
        mreq = struct.pack('4sl',socket.inet_aton(mcast_group),socket.INADDR_ANY)
        self.sock.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,mreq)
        self.active = True

    def compose(self):
        yield RichLog(highlight=True,markup=True)
        yield Input('',type='text',validate_on=['submitted'],
                    validators=[Function(self.text_input)])

    def text_input(self,value):
        
        if len(value)>self.max_message_size:
            value = value[:self.max_message_size]

        s = json.dumps({'name': self.myname, 'message': value}).encode('utf-8')
        self.sock.sendto(s,(self.mcast_group,self.mcast_port))
        self.query_one(Input).clear()

    def listener(self):
        goflag = True
        while goflag:
            s = self.sock.recv(BUFSIZE).decode()
            if (not self.active):
                goflag = False
            self.call_from_thread(self.receive_message,s)

    def on_mount(self):
        self.query_one(Input).focus()
        self.worker = self.run_worker(self.listener,thread=True)
        self.text_input(['Hello'])

    def receive_message(self,message):
        if (message is not None) and (message!='/quit'):
            msg = json.loads(message)
            if msg['name']==self.myname:
                t = '[italic blue]%s: %s'%(msg['name'],msg['message'])
            else:
                t = '[bold green]%s: %s'%(msg['name'],msg['message'])
            self.query_one(RichLog).write(t)

    def action_quit(self):
        self.active = False
        self.text_input('[Bye]')
        time.sleep(.1)
        self.exit()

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
