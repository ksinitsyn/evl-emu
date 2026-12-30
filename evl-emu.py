#!/usr/bin/env python3

"""
Support for DSC alarm control panels using IT-100 integration module by emulating an EnvisaLink EVL-4
"""

import argparse
import logging
import multiprocessing
import os
import signal
import socket
import sys

import serial

import links
from codes import (COMMAND_DESCRIPTIVE_ARMING_CONTROL, COMMAND_TIME_DATE_BCAST_CONTROL, COMMAND_TIME_STAMP_CONTROL, EVL_LOGIN_INTERACTION, dsc_send)
from handlers import PC5401, msghandler_dsc, msghandler_evl
from links import networkRead, networkWrite, serialRead, serialWrite
from zone_state import dsc_zone

REQUIREMENTS = ['pyserial']

DEFAULT_PARTITIONS = 1
DEFAULT_ZONES = 64

SERIAL_BAUD = 9600
NETWORK_HOST = '0.0.0.0'
NETWORK_PORT = 4025


def serial_port(env=os.environ, exists=os.path.exists):
	"""EVL_SERIAL_PORT if set, else the udev name if present, else the USB adapter."""
	return env.get('EVL_SERIAL_PORT') or ('/dev/it100' if exists('/dev/it100') else '/dev/ttyUSB0')


# Signal handler
def signal_handler(signal, frame):
	logger.info("Signal handler called with signal {}".format(signal))
	sys.exit(0)



# --------------------------------------------------------------------------------
#	MAIN
# --------------------------------------------------------------------------------

"""
	Startup serial I/O routines
	Wait for a network connection
	On connection:
		Handle client login
		Create network handler processes to read/write data from network queues
		Create event handler processes to do interactions
"""

if __name__ == "__main__":

	parser = argparse.ArgumentParser(description='Envisalink emulator for DSC-IT100')
	parser.add_argument('--debug', action='store_true', help="Enable debug messages")
	parser.add_argument('--info', action='store_true', help="Enable info messages")
	parser.add_argument('--hex', action='store_true', help="Add hex codes to debug messages")
	parser.add_argument('--console', action='store_true', help="enable logging to console")
	
	args = parser.parse_args()

	# Setup logging
	logger = logging.getLogger("evl-emu")
	links.HEX = args.hex
	#fileformatter = logging.Formatter(fmt='%(asctime)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
	fileformatter = logging.Formatter(fmt='%(asctime)s - %(message)s', datefmt='%m/%d %H:%M:%S')
	consoleformatter = logging.Formatter(fmt='%(asctime)s - %(message)s', datefmt='%H:%M:%S')
	logger.setLevel(logging.WARNING)

	# File log options (Just put in home directory for now)
	logpath = str(os.path.expanduser('~')) + '/evl-emu.log'
	fh = logging.FileHandler(logpath)
	fh.setFormatter(fileformatter)
	logger.addHandler(fh)

	# Console log options
	ch = logging.StreamHandler()
	ch.setFormatter(consoleformatter)

	if (args.info):
		logger.setLevel(logging.INFO)
	if (args.debug):
		logger.setLevel(logging.DEBUG)

	if (args.console):
		logger.addHandler(ch)

	try:
		logger.info("-------------------- STARTUP --------------------")
		logger.warning("Startup Process: {}".format(os.getpid()))

		# Open serial port
		ser = None
		ser = serial.Serial(serial_port(), SERIAL_BAUD, timeout=None)

		# Create socket
		sock = socket.socket()

		# Create shared queues for inter-process message handling
		readQueueSer = multiprocessing.Queue()
		writeQueueSer = multiprocessing.Queue()
		readQueueNet = multiprocessing.Queue()
		writeQueueNet = multiprocessing.Queue()
		
		# Create shared data space
		mgr = multiprocessing.Manager()
		zones = mgr.list()
		curent_part = mgr.Value(str,'0')

		# Allocate zone objects
		for z in range(DEFAULT_ZONES):
			zones.append(dsc_zone(zone=z))

		# Create and start serial I/O handlers
		p_serialread = multiprocessing.Process(target=serialRead, args=(readQueueSer, ser))
		p_serialwrite = multiprocessing.Process(target=serialWrite, args=(writeQueueSer, ser))
		p_serialread.start()
		p_serialwrite.start()

		# Create a signal object that will stop execution until a SIGINT or SIGTERM is received.  Don't start it yet.
		signal.signal(signal.SIGINT, signal_handler)
		signal.signal(signal.SIGTERM, signal_handler)

		# Initialize panel
		# - Disable timestamps
		writeQueueSer.put(dsc_send(COMMAND_TIME_STAMP_CONTROL + '0'))
		# - Disable time/date broadcast messages
		writeQueueSer.put(dsc_send(COMMAND_TIME_DATE_BCAST_CONTROL + '0'))
		if (PC5401 == True):
			# - Enable descriptive arming control
			writeQueueSer.put(dsc_send(COMMAND_DESCRIPTIVE_ARMING_CONTROL + '1'))
		# Setup a network socket and listen for connections
		sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
		sock.bind((NETWORK_HOST, NETWORK_PORT))
		sock.setblocking(1)
		sock.listen(5)
		logger.info ("EVL waiting for connection on {}:{}".format(NETWORK_HOST, str(NETWORK_PORT)))
		while(1):
			"""
				This should only attempt to handle one client at a time.
				If a new client connects, the queues are flushed and the network read/write threads are destroyed and recreated for the new connection.
				The client should immediately be sent the login interaction message to request authentication.
			"""
			# Wait for client connection.
			conn, addr = sock.accept()
			logger.warning ("Client connected: {}".format(addr))

			# Flush queues
			logger.debug ("Flushing queues")
			while ( readQueueSer.empty() == False ): readQueueSer.get()
			while ( readQueueNet.empty() == False ): readQueueNet.get()
			while ( writeQueueSer.empty() == False ): writeQueueSer.get()
			while ( writeQueueNet.empty() == False ): writeQueueNet.get()

			# Terminate any running network or msghandler threads
			logger.debug ("Terminating old processes")
			if 'p_networkread' in locals() and p_networkread.is_alive(): p_networkread.terminate()
			if 'p_networkwrite' in locals() and p_networkwrite.is_alive(): p_networkwrite.terminate()
			if 'p_msghandler_dsc' in locals() and p_msghandler_dsc.is_alive(): p_msghandler_dsc.terminate()
			if 'p_msghandler_evl' in locals() and p_msghandler_evl.is_alive(): p_msghandler_evl.terminate()
			
			# This should actually wait and confirm the threads are shutdown before continuing.
			while(1):
				if ('p_networkread' not in locals() or not p_networkread.is_alive()): break
			while(1):
				if ('p_networkwrite' not in locals() or not p_networkwrite.is_alive()): break
			while(1):
				if ('p_msghandler_dsc' not in locals() or not p_msghandler_dsc.is_alive()): break
			while(1):
				if ('p_msghandler_evl' not in locals() or not p_msghandler_evl.is_alive()): break
			logger.debug ("All processes are stopped, continuing.")

			# Create and start network I/O handlers
			logger.debug ("Creating new p_networkread and p_networkwrite")
			p_networkread = multiprocessing.Process(target=networkRead, args=(readQueueNet, conn))
			p_networkwrite = multiprocessing.Process(target=networkWrite, args=(writeQueueNet, conn))
			p_networkread.start()
			p_networkwrite.start()

			# Do client login process.  Send password request (3), get any response, then send success message (1)
			logger.info ("Doing client login")
			writeQueueNet.put(dsc_send(EVL_LOGIN_INTERACTION + '3'))
			login = readQueueNet.get(True, 10)
			writeQueueNet.put(dsc_send(EVL_LOGIN_INTERACTION + "1"))

			# Create and start message handlers
			logger.debug ("Creating new p_msghandler_dsc and p_msghandler_evl")
			p_msghandler_dsc = multiprocessing.Process(target=msghandler_dsc, args=(readQueueSer, writeQueueSer, writeQueueNet, zones, curent_part))
			p_msghandler_evl = multiprocessing.Process(target=msghandler_evl, args=(readQueueNet, writeQueueNet, writeQueueSer, zones, curent_part))
			p_msghandler_dsc.start()
			p_msghandler_evl.start()

			logger.info("Client ready.")
			
			
		# Now stop execution until a signal is received.  At this point, all of the work is being done by the subprocesses.
		signal.pause()

	except (serial.serialutil.SerialException):
		logger.error("Can't open port")
		
	except (KeyboardInterrupt, SystemExit):
		raise
	except:
		logger.debug("Caught exception in main: {}".format(sys.exc_info()[0]))
		raise
	finally:
		logger.debug("Terminating threads")
		if 'p_serialread' in locals() and p_serialread.is_alive(): p_serialread.terminate()
		if 'p_serialwrite' in locals() and p_serialwrite.is_alive(): p_serialwrite.terminate()
		if 'p_networkread' in locals() and p_networkread.is_alive(): p_networkread.terminate()
		if 'p_networkwrite' in locals() and p_networkwrite.is_alive(): p_networkwrite.terminate()
		if 'p_msghandler_dsc' in locals() and p_msghandler_dsc.is_alive(): p_msghandler_dsc.terminate()
		if 'p_msghandler_evl' in locals() and p_msghandler_evl.is_alive(): p_msghandler_evl.terminate()

		ser.close()
		sock.shutdown(socket.SHUT_RDWR)
		sock.close()

		logger.error("Exited.")
