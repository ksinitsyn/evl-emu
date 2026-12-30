"""Byte-level I/O for the IT-100 serial port and the EnvisaLink client socket."""
import inspect
import logging
import os
import sys
import time

from codes import (redact, dsc_checksum)

logger = logging.getLogger("evl-emu")
HEX = False	# set by evl-emu.py --hex


"""
	Listen to serial port and put incoming messages into the read queue
	- Only passes message content.  Checksum and CR/LF are removed.
"""
def serialRead(readQueueSer, port):
	logger.info("Starting {} ({})".format(inspect.stack()[0][3], os.getpid()))

	try:
		lastdatatime = time.time()
		msgbuf = ''
		
		while True:
			try:
				if (port.is_open):
					read_byte = port.read(1)
				else:
					logger.error("Serial port disconnected")
			except:
				raise IOError('Lost access to serial port')

			# If there is a long delay between messages while data is in the buffer, assume something went wrong and throw out the old data
			thisdatatime = time.time()
			if ( ((thisdatatime - lastdatatime) > 1.0) and (msgbuf.__len__() > 0) ):
				logger.info ("ERROR: flushing stale data from receive buffer {}".format(msgbuf))
				msgbuf=''

#			if (bytes(read_byte)[0] >= 128):
#				logger.error("Received invalid character in string {}".format(msgbuf))
#			if (not read_byte.isascii()):
			if (bytes(read_byte)[0] < 128):
				msgbuf += read_byte.decode('ASCII')
				lastdatatime = time.time()
			else:
				logger.error("Received invalid character in string {}".format(msgbuf))

			# If we have enough characters for a full message, start checking for CR/LR terminator
			if (msgbuf.__len__() >= 7):
				if (ord(msgbuf[msgbuf.__len__()-2]) == 0x0D and ord(msgbuf[msgbuf.__len__()-1]) == 0x0A):
					# Found terminator, message is complete.
					if (HEX):
						logger.debug ("DSC In  > {}   {}".format(":".join("{:02X}".format(ord(c)) for c in msgbuf), msgbuf[0:msgbuf.__len__() - 2] ))
					else:
						logger.debug ("DSC In  > {}".format(msgbuf[0:msgbuf.__len__() - 4] ))

					# Queue message if checksum OK
					msgdata = msgbuf[0:msgbuf.__len__() - 4]
					msgchksum = msgbuf[msgbuf.__len__() - 4:msgbuf.__len__() - 2]
					if (msgchksum == dsc_checksum(msgdata)):
						readQueueSer.put(msgdata)
					else:
						timestamp=time.strftime("[%H:%M:%S]", time.localtime())
						logger.debug ("{} DSC In  > Checksum error".format(timestamp))
					msgbuf = ''

	except KeyboardInterrupt:
		pass
	except:
		logger.debug("Caught exception in {}: {}".format(inspect.stack()[0][3], sys.exc_info()[0]))
		raise
	logger.info("Exiting {}".format(inspect.stack()[0][3]))
	return None


"""
	Pull messages from write queue and send them to the serial port
	- Does not add checksum or CR/LF
"""
def serialWrite(writeQueueSer, port):
	logger.info("Starting {} ({})".format(inspect.stack()[0][3], os.getpid()))

	try:
		while True:
			# Block until something is in the queue
			msg = writeQueueSer.get(True, None)

			# Send message
			shown = msg[0:msg.__len__() - 4]
			if (HEX and redact(shown) == shown):
				logger.debug ("DSC Out < {}   {}".format(":".join("{:02X}".format(ord(c)) for c in msg), shown ))
			else:
				logger.debug ("DSC Out < {}".format(redact(shown) ))

			port.write(bytes(msg, 'UTF-8'))

	except KeyboardInterrupt:
		pass
	except:
		logger.debug("Caught exception in {}: {}".format(inspect.stack()[0][3], sys.exc_info()[0]))
		raise
	logger.info("Exiting {}".format(inspect.stack()[0][3]))
	return None


"""
	Listen to socket connection and put incoming messages into the read queue
	This routine does not handle the actual connection, just interacting with the existing connection
	- Only passes message content.  Checksum and CR/LF are removed.
"""
def networkRead(readQueueNet, conn):
	logger.info("Starting {} ({})".format(inspect.stack()[0][3], os.getpid()))
	
	try:
		lastdatatime = time.time()
		msgbuf = ''
		
		while True:
			read_byte = conn.recv(1)

			if (read_byte == b''):
				raise NameError('Connection closed by client')

			# If there is a long delay between messages while data is in the buffer, assume something went wrong and throw out the old data
			thisdatatime = time.time()
			if ( ((thisdatatime - lastdatatime) > 0.5) and (msgbuf.__len__() > 0) ):
				logger.info ("ERROR: flushing stale data from receive buffer {}".format(redact(msgbuf)))
				msgbuf=''

			# Add each byte of received data to message buffer			
			msgbuf += read_byte.decode('ASCII')
			lastdatatime = time.time()

			# If we have enough characters for a full message, start checking for CR/LR terminator
			if (msgbuf.__len__() >= 7):
				if (ord(msgbuf[msgbuf.__len__()-2]) == 0x0D and ord(msgbuf[msgbuf.__len__()-1]) == 0x0A):
					# Found terminator, message is complete.
					shown = msgbuf[0:msgbuf.__len__() - 4]
					if (HEX and redact(shown) == shown):
						logger.debug ("EVL In  > {}   {}".format(":".join("{:02X}".format(ord(c)) for c in msgbuf), shown ))
					else:
						logger.debug ("EVL In  > {}".format(redact(shown) ))
					# Queue message if checksum OK
					msgdata = msgbuf[0:msgbuf.__len__() - 4]
					msgchksum = msgbuf[msgbuf.__len__() - 4:msgbuf.__len__() - 2]
					if (msgchksum == dsc_checksum(msgdata)):
						readQueueNet.put(msgdata)
					else:
						timestamp=time.strftime("[%H:%M:%S]", time.localtime())
						logger.debug ("{} EVL In  > Checksum error".format(timestamp))
					msgbuf = ''

	except NameError:
		logger.error ("Connection closed by client, terminating networkRead thread. ({})".format(os.getpid()))
		conn.close()
		return None
	except OSError:
		logger.error ("OSError: {}".format(inspect.stack()[0][3]))
		conn.close()
		return None
	except KeyboardInterrupt:
		pass
	except:
		logger.debug("Caught exception in {}: {} ({})".format(inspect.stack()[0][3], sys.exc_info()[0], os.getpid()))
		raise
	logger.info("Exiting {} ({})".format(inspect.stack()[0][3], os.getpid()))
	return None


"""
	Pull messages from write queue and send them to the socket connection
	- Does not add checksum or CR/LF
"""
def networkWrite(writeQueueNet, conn):
	logger.info("Starting {} ({})".format(inspect.stack()[0][3], os.getpid()))

	try:
		while True:
			# This should block until something is in the queue
			msg = writeQueueNet.get(True, None)

			# Print message and send it out the socket connection
			shown = msg[0:msg.__len__() - 4]
			if (HEX and redact(shown) == shown):
				logger.debug ("EVL Out < {}   {}".format(":".join("{:02X}".format(ord(c)) for c in msg), shown ))
			else:
				logger.debug ("EVL Out < {}".format(redact(shown) ))
			conn.send(bytes(msg, 'UTF-8'))

	except OSError:
		logger.error ("OSError: {} ({})".format(inspect.stack()[0][3], os.getpid()))
		conn.close()
		return None
	except KeyboardInterrupt:
		pass
	except:
		logger.debug("Caught exception in {}: {} ({})".format(inspect.stack()[0][3], sys.exc_info()[0], os.getpid()))
		raise
	logger.info("Exiting {} ({})".format(inspect.stack()[0][3], os.getpid()))
	return None
